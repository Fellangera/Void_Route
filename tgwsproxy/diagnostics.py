import errno

_WSA_EACCES = 10013
_WSA_EFAULT = 10014
_WSA_EADDRINUSE = 10048
_WSA_EADDRNOTAVAIL = 10049


def diagnose_listen_error(exc: BaseException) -> str:
    if isinstance(exc, OSError):
        err = exc.errno
        winerror = getattr(exc, "winerror", None)
        if err == errno.EADDRINUSE or winerror == _WSA_EADDRINUSE:
            return "tgws.error.port_busy"
        if err == errno.EACCES or winerror == _WSA_EACCES:
            return "tgws.error.permission"
        if (winerror in (_WSA_EFAULT, _WSA_EADDRNOTAVAIL)
                or err in (errno.EADDRNOTAVAIL, errno.EFAULT)):
            return "tgws.error.bad_address"
    return "tgws.error.crashed"
