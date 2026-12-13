import hearth as h
import ctypes as c
for url in ("https://youtu.be/0123456789A?si=xyz","https://www.youtube.com/watch?v=0123456789A&list=test"):
    assert h.source(url)=="https://www.youtube.com/watch?v=0123456789A"
for bad in ("file:///etc/passwd","https://evil.example/watch?v=0123456789A","--version","https://youtube.com/watch?v=;ls"):
    try:h.source(bad)
    except ValueError:continue
    raise AssertionError(bad)
m=c.CDLL('libmpv.so.2')
m.mpv_create.restype=c.c_void_p
p=c.c_void_p(m.mpv_create())
assert p
for item in h.command(h.source(str(h.DEMO)),30,False,"1080")[4].split()+['vo=null','ao=null','idle=yes','speed=5','terminal=yes']:
    k,v=item.split('=')
    assert m.mpv_set_option_string(p,k.encode(),v.encode())>=0,item
assert m.mpv_initialize(p)==0
assert m.mpv_command(p,(c.c_char_p*3)(b'loadfile',bytes(h.DEMO),None))==0
m.mpv_wait_event.restype=c.POINTER(c.c_int)
m.mpv_get_property_string.restype=c.c_char_p
for i in range(100):
    ev=m.mpv_wait_event(p,c.c_double(.15))[0]
    if ev==21:
        for key in [b'video-codec',b'audio-codec-name']:
            codec=m.mpv_get_property_string(p,key)
            print(key,codec)
            assert codec
        break
else:raise AssertionError("Playback failed")
m.mpv_terminate_destroy(p)
