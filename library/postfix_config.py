#!/usr/bin/python
# SPDX-License-Identifier: BSD-3-Clause

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
module: postfix_config
short_description: Manage individual settings in main.cf and services in master.cf
description:
  - Uses C(postconf), so settings, services and comments that are not named are left alone.
  - Changes are made and validated on a copy. The real files are replaced only if that succeeds.
  - Booleans are written as C(yes) and C(no), or C(y) and C(n) in the columns of master.cf.
  - Lists are joined with commas.
options:
  main:
    description: Parameters to set in main.cf.
    type: dict
    default: {}
  main_absent:
    description: Parameters to remove from main.cf, which restores the Postfix default.
    type: list
    elements: str
    default: []
  master:
    description:
      - Services to set in master.cf. The key is C(name/type), for example C(submission/inet).
      - A service is always written as a whole, so options that are not listed are removed.
      - Accepts C(command) (required), C(args), C(options), C(private), C(unpriv), C(chroot), C(wakeup)
        and C(maxproc). Columns default to C(-), except C(private), which is C(n) for inet services.
    type: dict
    default: {}
  master_absent:
    description: Services to remove from master.cf, as C(name/type).
    type: list
    elements: str
    default: []
  config_dir:
    description: Directory with main.cf and master.cf.
    type: path
    default: /etc/postfix
author:
  - klemens-starybrat
"""

import os
import re
import shutil
import tempfile

from ansible.module_utils.basic import AnsibleModule

FILES = ('main.cf', 'master.cf')
COLUMNS = ('private', 'unpriv', 'chroot', 'wakeup', 'maxproc')
SERVICE_KEYS = COLUMNS + ('command', 'args', 'options')
PARAMETER = re.compile(r'^[A-Za-z0-9_.-]+$')
SERVICE = re.compile(r'^[^\s/]\S*/(inet|unix|unix-dgram|fifo|pass)$')


class InvalidInput(Exception):
    pass


def to_value(name, value):
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if value is None:
        return ''
    if isinstance(value, dict):
        raise InvalidInput('%s: a dictionary is not a valid value' % name)
    if isinstance(value, (list, tuple)):
        return ', '.join(to_value(name, item) for item in value)
    value = str(value).strip()
    if '\n' in value:
        raise InvalidInput('%s: the value must be a single line' % name)
    return value


def check_parameter(name):
    if not PARAMETER.match(name):
        raise InvalidInput('%r is not a valid parameter name' % name)
    return name


def check_service(name):
    if not SERVICE.match(name):
        raise InvalidInput('%r is not a valid service, use name/type, for example submission/inet' % name)
    return name


def to_service(key, spec):
    """Return the master.cf line for a service."""
    check_service(key)
    if not isinstance(spec, dict) or not spec.get('command'):
        raise InvalidInput('%s: command is required' % key)
    unknown = sorted(set(spec) - set(SERVICE_KEYS))
    if unknown:
        raise InvalidInput('%s: unknown keys: %s' % (key, ', '.join(unknown)))

    name, kind = key.rsplit('/', 1)
    fields = [name, kind]
    for column in COLUMNS:
        value = spec.get(column)
        if value is None:
            # Postfix defaults to private, which doesn't make sense for inet services.
            value = 'n' if column == 'private' and kind == 'inet' else '-'
        elif isinstance(value, bool):
            value = 'y' if value else 'n'
        fields.append(str(value))

    fields.append(to_value(key, spec['command']))
    for option, value in (spec.get('options') or {}).items():
        check_parameter(option)
        value = to_value('%s/%s' % (key, option), value)
        if re.search(r'\s', value):
            fields += ['-o', '{ %s = %s }' % (option, value)]
        else:
            fields += ['-o', '%s=%s' % (option, value)]
    # Options have to come before other arguments, for example argv= of pipe(8).
    if spec.get('args'):
        fields.append(to_value(key, spec['args']))
    return '%s=%s' % (key, ' '.join(fields))


def read(path):
    with open(path) as f:
        return f.read()


def main():
    module = AnsibleModule(
        argument_spec=dict(
            main=dict(type='dict', default={}),
            main_absent=dict(type='list', elements='str', default=[]),
            master=dict(type='dict', default={}),
            master_absent=dict(type='list', elements='str', default=[]),
            config_dir=dict(type='path', default='/etc/postfix'),
        ),
        supports_check_mode=True,
    )
    params = module.params
    config_dir = params['config_dir']

    for present, absent in (('main', 'main_absent'), ('master', 'master_absent')):
        both = sorted(set(params[present]) & set(params[absent]))
        if both:
            module.fail_json(msg='Both set and removed: %s' % ', '.join(both))

    try:
        commands = [
            ['-e'] + ['%s=%s' % (check_parameter(k), to_value(k, v)) for k, v in params['main'].items()],
            ['-X'] + [check_parameter(name) for name in params['main_absent']],
            ['-Me'] + [to_service(k, v) for k, v in params['master'].items()],
            ['-MX'] + [check_service(name) for name in params['master_absent']],
        ]
    except InvalidInput as e:
        module.fail_json(msg=str(e))
    commands = [command for command in commands if len(command) > 1]

    postconf = module.get_bin_path('postconf', opt_dirs=['/usr/sbin'])
    if not postconf:
        if module.check_mode:
            module.exit_json(changed=bool(commands), msg='Postfix is not installed yet')
        module.fail_json(msg='postconf was not found, install Postfix first')

    work_dir = tempfile.mkdtemp(dir=module.tmpdir)
    before = {}
    for name in FILES:
        before[name] = read(os.path.join(config_dir, name))
        shutil.copy(os.path.join(config_dir, name), work_dir)

    for command in commands:
        module.run_command([postconf, '-c', work_dir] + command, check_rc=True)

    # Both commands fail if the file can't be parsed, and warn about parameters that don't exist.
    warnings = set()
    for command in ('-n', '-P'):
        dummy, dummy, err = module.run_command([postconf, '-c', work_dir, command], check_rc=True)
        warnings.update(re.findall(r'unused parameter: ([^=\s]+)', err))
    managed = set(params['main'])
    for service in params['master'].values():
        managed.update(service.get('options') or {})
    for name in sorted(warnings & managed):
        module.warn('Postfix does not use the parameter %s, check its spelling' % name)

    changed = []
    diff = []
    for name in FILES:
        after = read(os.path.join(work_dir, name))
        if after == before[name]:
            continue
        path = os.path.join(config_dir, name)
        changed.append(name)
        diff.append(dict(before=before[name], after=after, before_header=path, after_header=path))
        if not module.check_mode:
            module.atomic_move(os.path.join(work_dir, name), path)

    shutil.rmtree(work_dir, ignore_errors=True)
    module.exit_json(changed=bool(changed), files=changed, diff=diff)


if __name__ == '__main__':
    main()
