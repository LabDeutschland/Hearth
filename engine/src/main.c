#include <errno.h>
#include <fcntl.h>
#include <getopt.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/eventfd.h>

#include "wlr-layer-shell-unstable-v1-client-protocol.h"
#include <wayland-client.h>
#include <wayland-egl.h>

#include <glad/glad.h>
#include <glad/glad_egl.h>

#include <mpv/client.h>
#include <mpv/render_gl.h>

#include <cflogprinter.h>

typedef unsigned int uint;

struct wl_state {
    struct wl_display *display;
    struct wl_compositor *compositor;
    struct zwlr_layer_shell_v1 *layer_shell;
    struct wl_list outputs; // struct display_output::link
    char *monitor; // User selected output
    int surface_layer;
};

struct display_output {
    uint32_t wl_name;
    struct wl_output *wl_output;
    char *name;
    char *identifier;

    struct wl_state *state;
    struct wl_surface *surface;
    struct zwlr_layer_surface_v1 *layer_surface;
    struct wl_egl_window *egl_window;
    EGLSurface *egl_surface;

    uint32_t width, height;
    uint32_t scale;

    struct wl_list link;

    struct wl_callback *frame_callback;
    bool redraw_needed;
};
static EGLConfig egl_config;
static EGLDisplay egl_display;
static EGLContext egl_context;

static mpv_handle *mpv;
#include "hearth-mode.h"
static mpv_render_context *mpv_glcontext;
static int wakeup_fd;
static char *video_path;

// The player accepts only this small, internal interface. The GTK controller
// never passes shell commands, general mpv options, paths or URLs in argv.
static bool online, software, loop_video;
static const char *volume;
static const int VERBOSE = 0;
static const bool SHOW_OUTPUTS = false;

static void exit_mpvpaper(int reason) {
    // All resources belong to this short-lived child. Do not tear down the GL
    // context from libmpv's event thread while another thread is rendering.
    _exit(reason);
}

const static struct wl_callback_listener wl_surface_frame_listener;

static void render(struct display_output *output) {
    mpv_render_param render_params[] = {
        {MPV_RENDER_PARAM_OPENGL_FBO, &(mpv_opengl_fbo) {
            .fbo = 0,
            .w = output->width * output->scale,
            .h = output->height * output->scale,
        }},
        // Flip rendering (needed due to flipped GL coordinate system).
        {MPV_RENDER_PARAM_FLIP_Y, &(int){1}},
        // Do not wait for a fresh frame to render
        {MPV_RENDER_PARAM_BLOCK_FOR_TARGET_TIME, &(int){0}},
        {MPV_RENDER_PARAM_INVALID, NULL},
    };

    if (!eglMakeCurrent(egl_display, output->egl_surface, output->egl_surface, egl_context))
        cflp_error("Failed to make output surface current %s", eglGetErrorString(eglGetError()));

    glViewport(0, 0, output->width * output->scale, output->height * output->scale);

    // Render frame
    int mpv_err = mpv_render_context_render(mpv_glcontext, render_params);
    if (mpv_err < 0)
        cflp_error("Failed to render frame with mpv, %s", mpv_error_string(mpv_err));

    // Callback new frame
    output->frame_callback = wl_surface_frame(output->surface);
    wl_callback_add_listener(output->frame_callback, &wl_surface_frame_listener, output);
    output->redraw_needed = false;

    // Display frame
    if (!eglSwapBuffers(egl_display, output->egl_surface)) {
        cflp_error("Failed to swap egl buffers %s", eglGetErrorString(eglGetError()));
        wl_callback_destroy(output->frame_callback);
        output->frame_callback = NULL;
    }
    else {
        // Inform libmpv that the buffer has been presented so it can release any
        // associated GL fence objects and resources
        if (mpv_glcontext)
            mpv_render_context_report_swap(mpv_glcontext);
    }
}

static void frame_handle_done(void *data, struct wl_callback *callback, uint32_t frame_time) {
    (void)frame_time;
    struct display_output *output = data;
    wl_callback_destroy(callback);

    // Display is ready for new frame
    output->frame_callback = NULL;

    // Render next frame
    if (output->redraw_needed && !atomic_load(&hold_frame)) {
        if (VERBOSE == 2)
            cflp_info("%s is ready for MPV to render the next frame", output->name);
        render(output);
    }
}

const static struct wl_callback_listener wl_surface_frame_listener = {
    .done = frame_handle_done,
};


static void *handle_mpv_events(void *unused) {
    for (;;) {
        // Hearth 1.0.1 (2026-12-15): private control pipe, 0..100 volume, 101 pause, 102 play, 103 hold video, 104 mute.
        struct pollfd control = {STDIN_FILENO, POLLIN, 0};
        if (poll(&control, 1, 0) > 0) {
            unsigned char code;
            if (read(0, &code, 1) != 1) _exit(0);
            if(code<=100) {
                double volume=code;
                mpv_set_property(mpv, "volume", MPV_FORMAT_DOUBLE, &volume);
            } else if (code <= 104) {
                hearth_mode(code);
            }
        }
        mpv_event *event = mpv_wait_event(mpv, 0.02);
        if(event->event_id==MPV_EVENT_PLAYBACK_RESTART)
            fprintf(stderr, "HEARTH_READY\n");
        if(event->event_id==MPV_EVENT_END_FILE && event->data &&
            ((mpv_event_end_file*)event->data)->reason==MPV_END_FILE_REASON_ERROR)
            _exit(3);

        if (event->event_id == MPV_EVENT_SHUTDOWN)
            _exit(0);
    }
    return NULL;
}

static void init_threads(void) {
    pthread_t thread;
    if (pthread_create(&thread, NULL, handle_mpv_events, NULL))
        _exit(1);
}

static void option(const char *key, const char *value) {
    if (mpv_set_option_string(mpv, key, value) < 0) {
        fprintf(stderr, "Unsupported setting %s\n", key);
        _exit(71);
    }
}

static void read_field(FILE *file, char *out, size_t size) {
    if (!fgets(out, size, file) || !strchr(out, '\n') || strchr(out, '\r'))
        _exit(72);
    out[strcspn(out, "\n")] = '\0';
}

static void set_init_mpv_options(bool testing) {
    option("config", "no");
    option("load-scripts", "no");
    option("ytdl", "no");
    option("osc", "no");
    option("input-default-bindings", "no");
    option("input-terminal", "no");
    option("terminal", "no");
    option("sub-auto", "no");
    option("audio-file-auto", "no");
    option("osd-level", "0");
    option("panscan", "1");
    option("background-color", "#00000000");
    option("volume", volume);
    option("loop-file", loop_video ? "inf" : "no");
    option("hwdec", software ? "no" : "auto-safe");
    option("vo", testing ? "null" : "libmpv");
    if (testing) option("ao", "null");
    if (!online) {
        option("access-references", "no");
        video_path = "/input/video";
        return;
    }
    option("tls-verify", "yes");
    option("tls-ca-file", "/etc/ssl/certs/ca-certificates.crt");
    static char video[32770], audio[32770], agent[514];
    FILE *f = fopen("/run/source", "r");
    if (!f) _exit(72);
    read_field(f, video, sizeof video);
    read_field(f, audio, sizeof audio);
    read_field(f, agent, sizeof agent);
    if (fgetc(f) != EOF || strncmp(video, "https://", 8) ||
            (*audio && strncmp(audio, "https://", 8))) _exit(72);
    fclose(f);
    video_path = video;
    if (*agent) option("user-agent", agent);
    if (*audio) {
        // Set a one-element array. Do not split signed URLs at ':' or ','.
        mpv_node file = {.format = MPV_FORMAT_STRING, .u.string = audio};
        mpv_node_list list = {.num = 1, .values = &file};
        mpv_node array = {.format = MPV_FORMAT_NODE_ARRAY, .u.list = &list};
        if (mpv_set_option(mpv, "audio-files", MPV_FORMAT_NODE, &array) < 0)
            _exit(72);
    }
}

static bool setting_is(const char *name, const char *value) {
    char *result = mpv_get_property_string(mpv, name);
    bool ok = result && !strcmp(result, value);
    mpv_free(result);
    return ok;
}

// Check the same libmpv options as the real player without needing Wayland.
// The stream test never loads the supplied URLs. Local mode decodes our demo.
static int self_test(void) {
    mpv = mpv_create();
    if (!mpv) return 11;
    set_init_mpv_options(true);
    if (mpv_initialize(mpv) < 0) return 12;
    if (!setting_is("options/ytdl", "no")) return 13;
    if (!setting_is("options/load-scripts", "no")) return 14;
    if (online) {
        if (!setting_is("options/tls-verify", "yes")) return 15;
        mpv_node files = {0};
        if (mpv_get_property(mpv, "options/audio-files", MPV_FORMAT_NODE, &files) < 0 ||
            files.format != MPV_FORMAT_NODE_ARRAY || files.u.list->num != 1) return 16;
        mpv_free_node_contents(&files);
    } else {
        if (mpv_command(mpv, (const char *[]){"loadfile", video_path, NULL}) < 0) return 17;
        for (int i = 0; ; ++i) {
            mpv_event *e = mpv_wait_event(mpv, .1);
            if (e->event_id == MPV_EVENT_PLAYBACK_RESTART) break;
            if (i > 250 || e->event_id == MPV_EVENT_END_FILE) return 18;
        }
        char *video = mpv_get_property_string(mpv, "video-codec");
        char *audio = mpv_get_property_string(mpv, "audio-codec-name");
        if (!video || !audio) return 19;
        mpv_free(video);
        mpv_free(audio);
    }
    mpv_terminate_destroy(mpv);
    puts("OK");
    return 0;
}

// Sync fence tracking wrapper to resolve libmpv memory/descriptor leaks by returning NULL
static GLsync APIENTRY wrap_glFenceSync(GLenum condition, GLbitfield flags) {
    (void)condition;
    (void)flags;
    return NULL;
}

static void *get_proc_address_mpv(void *ctx, const char *name) {
    (void)ctx;
    if (strcmp(name, "glFenceSync") == 0) {
        return (void *)wrap_glFenceSync; // Redirect to wrapper returning NULL
    }
    return eglGetProcAddress(name);
}

static void render_update_callback(void *callback_ctx) {
    (void)callback_ctx;
    uint64_t inc = 1;
    if (write(wakeup_fd, &inc, sizeof(inc)) < 0) {
        cflp_error("Failed to write to wakeup eventfd");
        exit_mpvpaper(EXIT_FAILURE);
    }
}

static void init_mpv(const struct wl_state *state) {
    int mpv_err;

    mpv = mpv_create();
    if (!mpv) {
        cflp_error("Failed creating mpv context");
        exit_mpvpaper(EXIT_FAILURE);
    }

    set_init_mpv_options(false);

    mpv_err = mpv_initialize(mpv);
    if (mpv_err < 0) {
        cflp_error("Failed to init mpv, %s", mpv_error_string(mpv_err));
        exit_mpvpaper(EXIT_FAILURE);
    }

    // Have mpv render onto egl context
    mpv_render_param params[] = {
        {MPV_RENDER_PARAM_WL_DISPLAY, state->display},
        {MPV_RENDER_PARAM_API_TYPE, MPV_RENDER_API_TYPE_OPENGL},
        {MPV_RENDER_PARAM_OPENGL_INIT_PARAMS, &(mpv_opengl_init_params){
            .get_proc_address = get_proc_address_mpv,
        }},
        {MPV_RENDER_PARAM_INVALID, NULL},
    };
    mpv_err = mpv_render_context_create(&mpv_glcontext, mpv, params);
    if (mpv_err < 0) {
        cflp_error("Failed to initialize mpv GL context, %s", mpv_error_string(mpv_err));
        exit_mpvpaper(EXIT_FAILURE);
    }

    mpv_err = mpv_command(mpv, (const char *[]){"loadfile", video_path, NULL});
    if (mpv_err < 0) {
        cflp_error("Failed to load file, %s", mpv_error_string(mpv_err));
        exit_mpvpaper(EXIT_FAILURE);
    }

    // Wait for file to load
    mpv_event *event = mpv_wait_event(mpv, 1);
    time_t deadline = time(NULL)+100;
    while (event->event_id != MPV_EVENT_FILE_LOADED) {
        if(event->event_id==MPV_EVENT_END_FILE || event->event_id==MPV_EVENT_SHUTDOWN ||
           time(NULL)>deadline) {
            fprintf(stderr, "Hearth: media load failed or timed out.\n");
            _exit(3);
        }
        event = mpv_wait_event(mpv, 1);
    }
    // mpv must never idle
    mpv_command(mpv, (const char *[]){"set", "idle", "no", NULL});

    mpv_render_context_set_update_callback(mpv_glcontext, render_update_callback, NULL);
}

static void init_egl(struct wl_state *state) {
    egl_display = eglGetPlatformDisplay(EGL_PLATFORM_WAYLAND_KHR, state->display, NULL);
    if (egl_display == EGL_NO_DISPLAY) {
        cflp_error("Failed to get EGL display");
        exit_mpvpaper(EXIT_FAILURE);
    }
    if (!eglInitialize(egl_display, NULL, NULL)) {
        cflp_error("Failed to initialize EGL %s", eglGetErrorString(eglGetError()));
        exit_mpvpaper(EXIT_FAILURE);
    }

    eglBindAPI(EGL_OPENGL_API);
    const EGLint win_attrib[] = {
        EGL_SURFACE_TYPE, EGL_WINDOW_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT,
        EGL_RED_SIZE, 8,
        EGL_GREEN_SIZE, 8,
        EGL_BLUE_SIZE, 8,
        EGL_ALPHA_SIZE, 8,
        EGL_NONE
    };

    EGLint num_config;
    if (!eglChooseConfig(egl_display, win_attrib, &egl_config, 1, &num_config)) {
        cflp_error("Failed to set EGL frame buffer config %s", eglGetErrorString(eglGetError()));
        exit_mpvpaper(EXIT_FAILURE);
    }

    // Check for OpenGL compatibility for creating egl context
    static const struct { int major, minor; } gl_versions[] = {
        {4, 6}, {4, 5}, {4, 4}, {4, 3}, {4, 2}, {4, 1}, {4, 0},
        {3, 3}, {3, 2}, {3, 1}, {3, 0},
        {0, 0}
    };
    egl_context = NULL;
    for (uint i=0; gl_versions[i].major > 0; i++) {
        const EGLint ctx_attrib[] = {
            EGL_CONTEXT_MAJOR_VERSION, gl_versions[i].major,
            EGL_CONTEXT_MINOR_VERSION, gl_versions[i].minor,
            EGL_NONE
        };
        egl_context = eglCreateContext(egl_display, egl_config, EGL_NO_CONTEXT, ctx_attrib);
        if (egl_context) {
            if (VERBOSE)
                cflp_info("OpenGL %i.%i EGL context created", gl_versions[i].major, gl_versions[i].minor);
            break;
        }
    }
    if (!egl_context) {
        cflp_error("Failed to create EGL context %s", eglGetErrorString(eglGetError()));
        exit_mpvpaper(EXIT_FAILURE);
    }

    if (!eglMakeCurrent(egl_display, EGL_NO_SURFACE, EGL_NO_SURFACE, egl_context)) {
        cflp_error("Failed to make context current %s", eglGetErrorString(eglGetError()));
        exit_mpvpaper(EXIT_FAILURE);
    }

    if (!gladLoadGLLoader((GLADloadproc)eglGetProcAddress)) {
        cflp_error("Failed to load OpenGL %s", eglGetErrorString(eglGetError()));
        exit_mpvpaper(EXIT_FAILURE);
    }
}

static void destroy_display_output(struct display_output *output) {
    if (!output) return;

    wl_list_remove(&output->link);
    if (output->egl_surface) {
        if (eglGetCurrentSurface(EGL_DRAW) == output->egl_surface ||
            eglGetCurrentSurface(EGL_READ) == output->egl_surface)
            eglMakeCurrent(egl_display, EGL_NO_SURFACE, EGL_NO_SURFACE, egl_context);
        eglDestroySurface(egl_display, output->egl_surface);
    }
    if (output->egl_window)
        wl_egl_window_destroy(output->egl_window);
    if (output->layer_surface != NULL)
        zwlr_layer_surface_v1_destroy(output->layer_surface);
    if (output->surface != NULL)
        wl_surface_destroy(output->surface);
    if (output->frame_callback)
        wl_callback_destroy(output->frame_callback);
    wl_output_destroy(output->wl_output);

    free(output->name);
    free(output->identifier);
    free(output);
}

static void layer_surface_configure(void *data, struct zwlr_layer_surface_v1 *surface, uint32_t serial, uint32_t width,
        uint32_t height) {

    struct display_output *output = data;
    output->width = width;
    output->height = height;
    zwlr_layer_surface_v1_ack_configure(surface, serial);
    wl_surface_set_buffer_scale(output->surface, output->scale);

    // Ignore bad surfaces
    if (width == 0 || height == 0) return;

    if (!output->egl_window) {
        output->egl_window = wl_egl_window_create(output->surface, output->width * output->scale,
                output->height * output->scale);
        output->egl_surface = eglCreatePlatformWindowSurface(egl_display, egl_config, output->egl_window, NULL);
        if (!output->egl_surface) {
            cflp_error("Failed to create EGL surface for %s %s", output->name, eglGetErrorString(eglGetError()));
            destroy_display_output(output);
            return;
        }

        if (!eglMakeCurrent(egl_display, output->egl_surface, output->egl_surface, egl_context))
            cflp_error("Failed to make output surface current %s", eglGetErrorString(eglGetError()));
        eglSwapInterval(egl_display, 0);

        // After making EGL_NO_SURFACE current to a context
        // Only with the Nvidia Pro drivers will set the draw buffer state to GL_NONE
        // So we are going to force GL_BACK just like Mesa's EGL implementation
        glDrawBuffer(GL_BACK);

        glClearColor(0.0f, 0.0f, 0.0f, 0.0f);

        // Start render loop
        render(output);
    } else {
        wl_egl_window_resize(output->egl_window, output->width * output->scale, output->height * output->scale, 0, 0);
    }
}

static void layer_surface_closed(void *data, struct zwlr_layer_surface_v1 *surface) {
    (void)surface;

    struct display_output *output = data;
    if (VERBOSE)
        cflp_info("Destroying output %s (%s)", output->name, output->identifier);
    destroy_display_output(output);
}

static const struct zwlr_layer_surface_v1_listener layer_surface_listener = {
    .configure = layer_surface_configure,
    .closed = layer_surface_closed,
};

static void create_layer_surface(struct display_output *output) {
    output->surface = wl_compositor_create_surface(output->state->compositor);

    // Empty input region
    struct wl_region *input_region = wl_compositor_create_region(output->state->compositor);
    wl_surface_set_input_region(output->surface, input_region);
    wl_region_destroy(input_region);

    output->layer_surface = zwlr_layer_shell_v1_get_layer_surface(
        output->state->layer_shell, output->surface, output->wl_output, output->state->surface_layer, "mpvpaper");

    zwlr_layer_surface_v1_set_size(output->layer_surface, 0, 0);
    zwlr_layer_surface_v1_set_anchor(output->layer_surface,
        ZWLR_LAYER_SURFACE_V1_ANCHOR_TOP |
        ZWLR_LAYER_SURFACE_V1_ANCHOR_RIGHT |
        ZWLR_LAYER_SURFACE_V1_ANCHOR_BOTTOM |
        ZWLR_LAYER_SURFACE_V1_ANCHOR_LEFT
    );
    zwlr_layer_surface_v1_set_exclusive_zone(output->layer_surface, -1);
    zwlr_layer_surface_v1_add_listener(output->layer_surface, &layer_surface_listener, output);
    wl_surface_commit(output->surface);
}

static void output_geometry(void *data, struct wl_output *wl_output, int32_t x, int32_t y, int32_t physical_width,
        int32_t physical_height, int32_t subpixel, const char *make, const char *model, int32_t transform) { /* NOP */ }

static void output_mode(void *data, struct wl_output *wl_output, uint32_t flags, int32_t width, int32_t height,
        int32_t refresh) { /* NOP */ }

static void output_done(void *data, struct wl_output *wl_output) {
    (void)wl_output;

    struct display_output *output = data;

    // Find what monitors are listed seprated by spaces
    char *monitor_copy = strdup(output->state->monitor);
    bool name_ok = false;

    for (char *tok = strtok(monitor_copy, " \t"); tok; tok = strtok(NULL, " \t")) {
        if (strcmp(tok, output->name) == 0) {
            name_ok = true;
            break;
        }
    }
    free(monitor_copy);

    if (output->identifier) // Some compositors don't have an identifier for some reason
        name_ok = name_ok || (output->identifier[0] && strstr(output->state->monitor, output->identifier) != NULL);

    // Check for all other outputs types
    name_ok = name_ok ||
        strcmp(output->state->monitor, "*") == 0 ||
        strcasecmp(output->state->monitor, "all") == 0;


    if (name_ok && !output->layer_surface) {
        if (VERBOSE)
            cflp_info("Output %s (%s) selected", output->name, output->identifier);
        create_layer_surface(output);
    }
    if (!name_ok || (strcmp(output->state->monitor, "") == 0)) {
        if (SHOW_OUTPUTS) {
            if (output->name && output->identifier)
                cflp_info("Output: %s  Identifier: %s", output->name, output->identifier);
            else if (output->name)
                cflp_info("Output: %s", output->name);
        }
        destroy_display_output(output);
    }
}

static void output_scale(void *data, struct wl_output *wl_output, int32_t scale) {
    (void)wl_output;

    struct display_output *output = data;
    output->scale = scale;
}

static void output_name(void *data, struct wl_output *wl_output, const char *name) {
    (void)wl_output;

    struct display_output *output = data;
    output->name = strdup(name);
}

static void output_description(void *data, struct wl_output *wl_output, const char *description) {
    (void)wl_output;

    struct display_output *output = data;

    // wlroots currently sets the description to `make model serial (name)`
    // Having `(name)` is redundant and must be removed to have a clean identifier.
    // If this changes in the future, this will need to be modified.
    const char *paren = strrchr(description, '(');
    if (paren) {
        size_t length = paren - description;
        output->identifier = calloc(length, sizeof(char));
        if (!output->identifier) {
            cflp_warning("Failed to allocate output identifier");
            return;
        }
        strncpy(output->identifier, description, length);
        output->identifier[length - 1] = '\0';
    } else {
        output->identifier = strdup(description);
    }
}

static const struct wl_output_listener output_listener = {
    .geometry = output_geometry,
    .mode = output_mode,
    .done = output_done,
    .scale = output_scale,
    .name = output_name,
    .description = output_description,
};

static void handle_global(void *data, struct wl_registry *registry, uint32_t name, const char *interface,
        uint32_t version) {
    (void)version;

    struct wl_state *state = data;
    if (strcmp(interface, wl_compositor_interface.name) == 0) {
        state->compositor = wl_registry_bind(registry, name, &wl_compositor_interface, 4);
    } else if (strcmp(interface, wl_output_interface.name) == 0) {
        struct display_output *output = calloc(1, sizeof(struct display_output));
        output->scale = 1; // Default to no scaling
        output->state = state;
        output->wl_name = name;
        output->wl_output = wl_registry_bind(registry, name, &wl_output_interface, 4);
        wl_output_add_listener(output->wl_output, &output_listener, output);
        wl_list_insert(&state->outputs, &output->link);

    } else if (strcmp(interface, zwlr_layer_shell_v1_interface.name) == 0) {
        state->layer_shell = wl_registry_bind(registry, name, &zwlr_layer_shell_v1_interface, 1);
    }
}

static void handle_global_remove(void *data, struct wl_registry *registry, uint32_t name) {
    (void)registry;

    struct wl_state *state = data;
    struct display_output *output, *tmp;
    wl_list_for_each_safe(output, tmp, &state->outputs, link) {
        if (output->wl_name == name) {
            cflp_info("Destroying output %s (%s)", output->name, output->identifier);
            destroy_display_output(output);
            break;
        }
    }
}

static const struct wl_registry_listener registry_listener = {
    .global = handle_global,
    .global_remove = handle_global_remove,
};


int main(int argc, char **argv) {
    if (argc != 5 && argc != 6) return 2;
    online = !strcmp(argv[1], "stream");
    volume = argv[2];
    loop_video = !strcmp(argv[3], "loop");
    software = !strcmp(argv[4], "cpu");
    if ((!online && strcmp(argv[1], "local")) ||
        (!loop_video && strcmp(argv[3], "once")) ||
        (!software && strcmp(argv[4], "gpu")) ||
        !*volume || strlen(volume) > 3 || strspn(volume, "0123456789") != strlen(volume) ||
        atoi(volume) > 100) return 2;
    if (argc == 6) return !strcmp(argv[5], "--self-test") ? self_test() : 2;
    struct wl_state state = {0};
    wl_list_init(&state.outputs);
    state.monitor = "ALL";
    state.surface_layer = ZWLR_LAYER_SHELL_V1_LAYER_BACKGROUND;

    // Create eventfd for checking render_update_callback()
    wakeup_fd = eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK | EFD_SEMAPHORE);
    if (wakeup_fd == -1) {
        cflp_error("Creating eventfd failed.");
        return EXIT_FAILURE;
    }

    // Connect to Wayland compositor
    state.display = wl_display_connect(NULL);
    if (!state.display) {
        cflp_error("Unable to connect to the compositor.\n"
                          "If your compositor is running, check or set the WAYLAND_DISPLAY environment variable.");
        return EXIT_FAILURE;
    }
    if (VERBOSE)
        cflp_success("Connected to Wayland compositor");

    // Don't start egl and mpv if just displaying outputs
    if (!SHOW_OUTPUTS) {
        // Init render before outputs
        init_egl(&state);
        if (VERBOSE)
            cflp_success("EGL initialized");
        init_mpv(&state);
        init_threads();
        if (VERBOSE)
            cflp_success("MPV initialized");
    }

    // Setup wayland surfaces
    struct wl_registry *registry = wl_display_get_registry(state.display);
    wl_registry_add_listener(registry, &registry_listener, &state);
    wl_display_roundtrip(state.display);
    if (state.compositor == NULL || state.layer_shell == NULL) {
        cflp_error("Missing a required Wayland interface");
        return EXIT_FAILURE;
    }

    // Check outputs
    wl_display_roundtrip(state.display);
    if (SHOW_OUTPUTS)
        exit(EXIT_SUCCESS);
    if (wl_list_empty(&state.outputs)) {
        cflp_error(":/ sorry about this but we can't seem to find any output.");
        return EXIT_FAILURE;
    }

    // Main Loop
    while (true) {
        struct pollfd fds[2];
        fds[0].fd = wl_display_get_fd(state.display);
        fds[0].events = POLLIN;
        fds[1].fd = wakeup_fd;
        fds[1].events = POLLIN;

        // First make sure to call wl_display_prepare_read() before poll() to avoid deadlock
        int wl_display_prepare_read_state = wl_display_prepare_read(state.display);

        // Next flush just before poll()
        if (wl_display_flush(state.display) == -1 && errno != EAGAIN)
            break;

        // Wait for a mpv callback or wl_display event within 10ms
        if (poll(fds, sizeof(fds) / sizeof(fds[0]), 10) == -1 && errno != EINTR)
            break;

        // If wl_display_prepare_read() was successful as 0
        if (wl_display_prepare_read_state == 0) {
            // Read if we have wl_display events after poll()
            if (fds[0].revents & POLLIN) {
                wl_display_read_events(state.display);
            } else { // Otherwise we must cancel the read
                wl_display_cancel_read(state.display);
            }
        }
        // Lastly process wl_display events without blocking
        if (wl_display_dispatch_pending(state.display) == -1)
            break;

        // MPV is ready to draw a new frame
        if (fds[1].revents & POLLIN) {
            // Empty the eventfd
            uint64_t tmp;
            if (read(wakeup_fd, &tmp, sizeof(tmp)) == -1)
                break;

            mpv_render_context_update(mpv_glcontext);

            // Keep the last submitted buffers visible. Consume frame timing without
            // drawing or swapping a new image while the audio clock advances.
            if (atomic_load(&hold_frame)) {
                int skip = 1, block = 0;
                mpv_render_param params[] = {
                    {MPV_RENDER_PARAM_SKIP_RENDERING, &skip},
                    {MPV_RENDER_PARAM_BLOCK_FOR_TARGET_TIME, &block},
                    {MPV_RENDER_PARAM_INVALID, NULL}
                };
                mpv_render_context_render(mpv_glcontext, params);
                mpv_render_context_report_swap(mpv_glcontext);
                continue;
            }

            // Draw frame for all outputs
            struct display_output *output, *tmp_output;
            wl_list_for_each_safe(output, tmp_output, &state.outputs, link) {
                // Redraw immediately if not waiting for frame callback
                if (output->frame_callback == NULL) {
                    // Avoid crash when output is destroyed
                    if (output->egl_window && output->egl_surface) {
                        if (VERBOSE == 2)
                            cflp_info("MPV is ready to render the next frame for %s", output->name);
                        render(output);
                    }
                } else {
                    output->redraw_needed = true;
                }
            }
        }
    }

    struct display_output *output, *tmp_output;
    wl_list_for_each_safe(output, tmp_output, &state.outputs, link) { destroy_display_output(output); }

    return EXIT_SUCCESS;
}
