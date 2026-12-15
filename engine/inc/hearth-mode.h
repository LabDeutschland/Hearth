// Hearth 1.0.1. Called on mpv's event thread. Only the renderer reads hold_frame.
#include <stdatomic.h>
static atomic_bool hold_frame = false;

static void hearth_mode(unsigned char code) {
    // Mute before resuming when moving directly from full pause to silent video.
    int pause = code == 101;
    int mute = code == 104;
    if (pause) mpv_set_property(mpv, "pause", MPV_FORMAT_FLAG, &pause);
    mpv_set_property(mpv, "mute", MPV_FORMAT_FLAG, &mute);
    atomic_store(&hold_frame, code == 103);
    if (!pause) mpv_set_property(mpv, "pause", MPV_FORMAT_FLAG, &pause);
}
