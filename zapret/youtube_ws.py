import os

_ACTIONS = {
    "ws-fake": [
        "--lua-desync=fake:blob=gz:tcp_seq=-10000:tcp_ack=-66000:ip_id=zero:repeats=5",
        "--lua-desync=multidisorder:pos=1,midsld:ip_id=zero",
    ],
    "ws-disorder": ["--lua-desync=multidisorder:pos=1,midsld-1:ip_id=zero"],
    "ws-disorder2": ["--lua-desync=multidisorder:pos=1,sld+2,midsld+2,endhost-3:ip_id=zero"],
}
_BLOBS = {"ws-fake": ["--blob=gz:0x00000000"]}


def youtube_ws_args(mode: str, lua_dir: str) -> tuple[list[str], list[str]]:
    if mode == "disabled":
        return [], []
    actions = _ACTIONS[mode]
    options = [
        "--wf-tcp-empty=1",
        "--ipcache-hostname=1",
        f"--lua-init=@{os.path.join(lua_dir, 'wssize-compensate.lua')}",
        f"--lua-init=@{os.path.join(lua_dir, 'wssize-retry.lua')}",
        *_BLOBS.get(mode, []),
    ]
    profile = [
        "--name=GooglevideoWS",
        "--filter-tcp=443",
        "--hostlist-domains=googlevideo.com",
        "--payload=all",
        "--in-range=-s1",
        "--lua-desync=wssize_first_retry",
        "--lua-desync=wssize_compensate",
        "--in-range=x",
        "--lua-desync=wssize:wsize=1:scale=1",
        "--payload=tls_client_hello",
        *actions,
        "--new",
    ]
    return options, profile
