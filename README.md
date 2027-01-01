Ansible role: Postfix
=====================

An Ansible role that installs Postfix on Debian/Ubuntu and manages individual settings in `main.cf` and `master.cf`.

Requirements
------------

ansible-core 2.16 or newer. Tested on Ubuntu 24.04, Ubuntu 26.04 and Debian 13 Trixie.

Role Variables
--------------

Available variables are listed below, along with default values (see defaults/main.yml).

The role only changes the settings and services that you name. Everything else in `main.cf` and `master.cf` is left alone, so other roles can manage their own settings. Removing something from these variables does not remove it from the server, list it in the matching `_absent` variable instead.

```yaml
postfix_main: {}
postfix_main_absent: []
```
Parameters to set in `main.cf`, and names of parameters to remove from it, which restores the Postfix default. See `postconf(5)`.
```yaml
postfix_master: {}
postfix_master_absent: []
```
Services to set in `master.cf`, and services to remove from it. Services are identified by `name/type`, for example `submission/inet`. See `master(5)`. Each service accepts:
- `command`: the Postfix daemon to run, required,
- `options`: parameters that override `main.cf` for this service,
- `args`: other arguments of the command, for example for `pipe`,
- `private`, `unpriv`, `chroot`, `wakeup`, `maxproc`: columns of `master.cf`. The default is `-`, except `private`, which is `n` for `inet` services.

A service is always written as a whole. Options that you don't list are removed from it, so a service should be managed by one role only.

In both files booleans are written the way Postfix expects them, and lists are joined with commas. You get a warning if Postfix does not know a parameter.
```yaml
postfix_service_state: started
postfix_service_enabled: true
```
The state in which the Postfix service should be after this role runs, and whether to enable the service on startup.

Dependencies
------------

None.

Example Playbook
----------------

A relay that sends everything through another server:
```yaml
- hosts: all
  roles:
    - role: klemens-starybrat.postfix
      vars:
        postfix_main:
          relayhost: '[smtp.example.com]:587'
          inet_interfaces: all
          disable_vrfy_command: true
          smtp_tls_security_level: encrypt
          message_size_limit: 20480000
```
A relay whose users log in on port 587, and only there, using the `dovecotsasl` role:
```yaml
- hosts: all
  roles:
    - role: klemens-starybrat.postfix
      vars:
        postfix_main:
          inet_interfaces: all
        postfix_master:
          submission/inet:
            command: smtpd
            options:
              syslog_name: postfix/submission
              smtpd_tls_security_level: encrypt
              smtpd_sasl_auth_enable: true
              smtpd_sasl_type: dovecot
              smtpd_sasl_path: private/auth
              smtpd_relay_restrictions: [permit_sasl_authenticated, reject]
    - role: klemens-starybrat.dovecotsasl
      vars:
        dovecotsasl_postfix_config_enabled: false
```

Testing
-------

The tests use Molecule and need Docker and rsync. They run on Ubuntu 24.04, Ubuntu 26.04 and Debian 13 (Trixie).
```sh
pip install -r https://raw.githubusercontent.com/klemens-starybrat/ansible-role-ci/main/requirements.txt
molecule test --all
```
- `default` applies the role with default variables.
- `config` sets and removes settings and services, and checks that the rest of the files is unchanged.
- `dovecotsasl` applies this role together with `klemens-starybrat.dovecotsasl` and logs in on port 25.
- `submission` does the same, but allows logins on port 587 only.

The containers run systemd and are privileged.

License
-------

BSD-3-Clause

Author Information
------------------

This role was created in 2025 by Klemens Starybrat.
