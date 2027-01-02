"""Interpret only strict boolean/integer snapshots, never raw config or log strings."""

from app.engines.network.models import ConfigurationCheck, Control, SshConfigurationSnapshot


def analyze(snapshot: SshConfigurationSnapshot) -> tuple[ConfigurationCheck, ...]:
    observed = {
        Control.PASSWORD_DISABLED: not snapshot.password_authentication,
        Control.INTERACTIVE_DISABLED: not snapshot.keyboard_interactive_authentication,
        Control.ROOT_DISABLED: not snapshot.permit_root_login,
        Control.PUBLIC_KEY_REQUIRED: snapshot.public_key_authentication
        and snapshot.public_key_required,
        Control.FORWARDING_DISABLED: snapshot.forwarding_disabled,
        Control.TTY_DISABLED: not snapshot.permit_tty,
        Control.SINGLE_AUTH_TRY: snapshot.max_auth_tries == 1,
        Control.SINGLE_SESSION: snapshot.max_sessions == 1,
    }
    return tuple(ConfigurationCheck(control=key, observed=value) for key, value in observed.items())
