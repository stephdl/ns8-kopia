# Stand-in for the NS8 core agent module: only the names the module scripts use.
SD_ERR = "<3>"
SD_WARNING = "<4>"
SD_NOTICE = "<5>"
SD_INFO = "<6>"
SD_DEBUG = "<7>"

# Tests replace this to change what the smarthost answers
SMARTHOST = {
    "enabled": True,
    "host": "smtp.test.example.org",
    "port": 25,
    "encrypt_smtp": "none",
    "tls_verify": True,
    "username": "",
    "password": "",
}


def redis_connect(use_replica=False, privileged=False, decode_responses=True):
    return None


def get_smarthost_settings(rdb):
    return dict(SMARTHOST)


def assert_exp(exp, message="Assertion failed"):
    if not exp:
        raise AssertionError(message)
