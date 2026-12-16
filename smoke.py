"""Offline checks with the compiled player on a headless Ubuntu runner."""
import hearth as h
import sandbox
for url in ("https://youtu.be/0123456789A?si=xyz","https://www.youtube.com/watch?v=0123456789A&list=test"):
    assert h.source(url)=="https://www.youtube.com/watch?v=0123456789A"
for bad in ("file:///etc/passwd","https://evil.example/watch?v=0123456789A","--version","https://youtube.com/watch?v=;ls"):
    try:h.source(bad)
    except ValueError:continue
    raise AssertionError(bad)
sandbox.self_test(debug=True)
print("Sandbox, video, audio and direct stream settings OK")
