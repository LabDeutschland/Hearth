// SPDX-License-Identifier: GPL-3.0-only
// Only the compositor's activated, minimized and app-id events affect the result.
// Emit a single bit to Hearth. Window titles are never recorded.
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <sys/prctl.h>
#include <unistd.h>
#include <wayland-client.h>
#include "cosmic.h"
#include "wlr-foreign-toplevel-management-unstable-v1-client-protocol.h"

// Bind protocol v1. The workspace and ext globals are never bound by this client.
// Supply descriptors for unused type references in the generated metadata.
const struct wl_interface zcosmic_workspace_handle_v1_interface = { "zcosmic_workspace_handle_v1", 1, 0, NULL, 0, NULL };
const struct wl_interface ext_workspace_handle_v1_interface = { "ext_workspace_handle_v1", 1, 0, NULL, 0, NULL };
const struct wl_interface ext_foreign_toplevel_handle_v1_interface = { "ext_foreign_toplevel_handle_v1", 1, 0, NULL, 0, NULL };

typedef struct zcosmic_toplevel_handle_v1 cosmic;
typedef struct zcosmic_toplevel_info_v1 info;
typedef struct zwlr_foreign_toplevel_handle_v1 wlr;
typedef struct zwlr_foreign_toplevel_manager_v1 manager;
struct window { bool hearth, active, blocking; };
static int count, previous = -1;
static uint32_t cosmic_id, wlr_id, bound;

static void emit(void) {
    if (previous != (count > 0)) {
        previous = count > 0;
        puts(previous ? "1" : "0");
        fflush(stdout);
    }
}
static void commit(struct window *w) {
    bool blocks = w->active && !w->hearth;
    count += (int)blocks - (int)w->blocking;
    w->blocking = blocks;
}
static void forget(struct window *w) {
    count -= w->blocking;
    free(w);
}
static void app(struct window *w, const char *id) {
    w->hearth = id && (!strcasecmp(id, "hearth") || !strcasecmp(id, "hearth.desktop"));
}
static void states(struct window *w, struct wl_array *a, uint32_t selected, uint32_t hidden) {
    uint32_t *s;
    bool focused = false, minimized = false;
    wl_array_for_each(s, a) {
        focused |= *s == selected;
        minimized |= *s == hidden;
    }
    w->active = focused && !minimized;
}
static void c_close(void*d, cosmic*h){ forget(d); zcosmic_toplevel_handle_v1_destroy(h); }
static void c_done(void*d, cosmic*h){ commit(d); }
static void c_title(void*d, cosmic*h, const char*t){}
static void c_id(void*d, cosmic*h, const char*t){ app(d,t); }
static void c_out(void*d, cosmic*h, struct wl_output*o){}
static void c_ws(void*d, cosmic*h, struct zcosmic_workspace_handle_v1*w){}
static void c_state(void*d, cosmic*h, struct wl_array*a){
    states(d,a,ZCOSMIC_TOPLEVEL_HANDLE_V1_STATE_ACTIVATED,ZCOSMIC_TOPLEVEL_HANDLE_V1_STATE_MINIMIZED);
}
static const struct zcosmic_toplevel_handle_v1_listener cl = {
    .closed=c_close, .done=c_done, .title=c_title, .app_id=c_id, .output_enter=c_out,
    .output_leave=c_out, .workspace_enter=c_ws, .workspace_leave=c_ws, .state=c_state
};
static void c_open(void*d,info*m,cosmic*h){
    struct window *w=calloc(1,sizeof(*w));
    if(!w || zcosmic_toplevel_handle_v1_add_listener(h,&cl,w)<0) _exit(4);
}
static void c_finish(void*d,info*m){ _exit(3); }
static const struct zcosmic_toplevel_info_v1_listener cm = { .toplevel=c_open, .finished=c_finish };

static void w_close(void*d,wlr*h){ forget(d); zwlr_foreign_toplevel_handle_v1_destroy(h); }
static void w_done(void*d,wlr*h){ commit(d); }
static void w_title(void*d,wlr*h,const char*t){}
static void w_id(void*d,wlr*h,const char*t){ app(d,t); }
static void w_out(void*d,wlr*h,struct wl_output*o){}
static void w_state(void*d,wlr*h,struct wl_array*a){
    states(d,a,ZWLR_FOREIGN_TOPLEVEL_HANDLE_V1_STATE_ACTIVATED,ZWLR_FOREIGN_TOPLEVEL_HANDLE_V1_STATE_MINIMIZED);
}
static const struct zwlr_foreign_toplevel_handle_v1_listener wl = {
    .closed=w_close, .done=w_done, .title=w_title, .app_id=w_id,
    .output_enter=w_out, .output_leave=w_out, .state=w_state
};
static void w_open(void*d,manager*m,wlr*h){
    struct window *w=calloc(1,sizeof(*w));
    if(!w || zwlr_foreign_toplevel_handle_v1_add_listener(h,&wl,w)<0) _exit(4);
}
static void w_finish(void*d,manager*m){ _exit(3); }
static const struct zwlr_foreign_toplevel_manager_v1_listener wm = { .toplevel=w_open, .finished=w_finish };
static void global(void*d, struct wl_registry*r,uint32_t name,const char*id,uint32_t v){
    if (!strcmp(id,zcosmic_toplevel_info_v1_interface.name)) cosmic_id=name;
    if (!strcmp(id,zwlr_foreign_toplevel_manager_v1_interface.name)) wlr_id=name;
}
static void removed(void*d,struct wl_registry*r,uint32_t id){
    if(id==bound) _exit(3);
    if(id==cosmic_id) cosmic_id=0;
    if(id==wlr_id) wlr_id=0;
}
static const struct wl_registry_listener reg = { .global=global, .global_remove=removed };

int main(void) {
    pid_t parent=getppid();
    if (prctl(PR_SET_PDEATHSIG,SIGTERM) || getppid()!=parent) return 1;
    struct wl_display *d=wl_display_connect(NULL);
    if(!d) return 2;
    struct wl_registry *r=wl_display_get_registry(d);
    if(!r || wl_registry_add_listener(r,&reg,NULL)<0 || wl_display_roundtrip(d)<0) return 2;
    if(cosmic_id){
        bound=cosmic_id;
        info *m=wl_registry_bind(r,bound,&zcosmic_toplevel_info_v1_interface,1);
        if(!m || zcosmic_toplevel_info_v1_add_listener(m,&cm,NULL)<0) return 2;
    } else if(wlr_id){
        bound=wlr_id;
        manager *m=wl_registry_bind(r,bound,&zwlr_foreign_toplevel_manager_v1_interface,1);
        if(!m || zwlr_foreign_toplevel_manager_v1_add_listener(m,&wm,NULL)<0) return 2;
    } else return 3;
    if(wl_display_roundtrip(d)<0) return 2;
    emit();
    while(wl_display_dispatch(d)>=0) emit();
    return 2;
}
