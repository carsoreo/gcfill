/* gcfill - any controller in the empty slots of a GameCube controller adapter, for Dolphin on Linux
 * Copyright (c) 2026 carsoreo, MIT license
 *
 * Loaded into Dolphin with LD_PRELOAD, it stands between Dolphin and libusb's read from the adapter. The adapter sends one report
 * of 37 bytes for all four slots. A slot with a GameCube controller goes through byte for byte. A slot without one gets the state
 * of a connected gamepad, in the adapter's own format. Dolphin sees four GameCube controllers and needs no setup for them.
 *
 * Two threads keep the gamepads: one finds them, which can take half a second, the other only reads them. The read from the
 * adapter itself never waits for either.
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <math.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/inotify.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

enum { SIZE = 37, SLOTS = 4, MOST = 8, NEUTRAL = 100 };   /* NEUTRAL: ms at rest when a pad joins; the game takes its middle from the first. Not a count: an adapter sends 125 to 1000 a second */

enum { FREE, PLAYS, LEFT };                               /* the finder makes FREE to PLAYS and LEFT to FREE, the reader PLAYS to LEFT */

struct pad {
    _Atomic int state; int fd, number, code[6], swapped; struct input_absinfo abs[6];      /* code: this pad's axes, -1: it has none */
    _Atomic uint64_t now;                                 /* the 8 bytes of a slot after its first: always whole */
    _Atomic int here;                                     /* counts up at every connection; 0: gone */
};
static struct pad pads[MOST];

/* ---- from a pad to the bytes of a slot */

static uint64_t rest(void) { uint8_t b[8] = { 0, 0, 128, 128, 128, 128, 0, 0 }; uint64_t v; memcpy(&v, b, 8); return v; }

static double part(const struct input_absinfo *a, int value) {        /* -1 to 1 */
    double half = (a->maximum - (double)a->minimum) / 2;
    return half > 0 ? (value - a->minimum - half) / half : 0;
}

static void stick(double x, double y, uint8_t *out) {                 /* round, 100 of 127 at the rim as a GameCube stick; still at rest */
    double far = hypot(x, y), dead = .06, go;
    if (far < dead) { out[0] = out[1] = 128; return; }
    go = (far - dead) / (1 - dead); if (go > 1) go = 1;
    out[0] = (uint8_t)lround(128 + 100 * go * x / far); out[1] = (uint8_t)lround(128 - 100 * go * y / far);        /* up is more */
}

static int swap_ab;                                       /* GCFILL_SWAP_AB=1: A is the bottom button, B the right one */

/* keys: bit 0 to 7: right, bottom, top, left (A B X Y where the GameCube has them), left shoulder, right shoulder, start, select */
uint64_t gcfill_bytes(unsigned keys, const double axis[6], int hatx, int haty) {
    uint8_t b[8] = { 0 }; double l = (axis[4] + 1) / 2, r = (axis[5] + 1) / 2; uint64_t v;
    if (swap_ab) keys = (keys & ~3u) | (keys & 1) << 1 | (keys >> 1 & 1);
    b[0] = (keys & 15) | (hatx < 0) << 4 | (hatx > 0) << 5 | (haty > 0) << 6 | (haty < 0) << 7;
    b[1] = (keys >> 6 & 1) | (keys >> 5 & 1) << 1 | (r > .9) << 2 | (l > .9) << 3;                      /* start, Z, R, L */
    stick(axis[0], axis[1], b + 2); stick(axis[2], axis[3], b + 4); b[6] = (uint8_t)lround(l * 255); b[7] = (uint8_t)lround(r * 255);
    memcpy(&v, b, 8); return v;
}

/* ---- who plays where */

struct seat { int pad, joined; int64_t rests; };          /* pad: its index or -1; rests: until then, in ms */
static struct seat seats[SLOTS] = { { -1, 0, 0 }, { -1, 0, 0 }, { -1, 0, 0 }, { -1, 0, 0 } };

void gcfill_merge(uint8_t *report, const int here[MOST], const uint64_t now[MOST], struct seat *seat, int64_t ms) {
    int sits[MOST] = { 0 };
    for (int s = 0; s < SLOTS; s++) {
        int p = seat[s].pad;
        if (p >= 0 && (here[p] != seat[s].joined || report[1 + 9 * s] & 0x30)) seat[s].pad = p = -1;    /* asleep, or a controller was plugged in here */
        if (p >= 0) sits[p] = 1;
    }
    for (int p = 0; p < MOST; p++)
        for (int s = 0; here[p] && !sits[p] && s < SLOTS; s++)
            if (seat[s].pad < 0 && !(report[1 + 9 * s] & 0x30)) { seat[s] = (struct seat){ p, here[p], ms + NEUTRAL }; sits[p] = 1; }
    for (int s = 0; s < SLOTS; s++) {
        uint64_t v; int p = seat[s].pad;
        if (p < 0) continue;
        v = ms < seat[s].rests ? rest() : now[p];
        report[1 + 9 * s] = 0x14; memcpy(report + 2 + 9 * s, &v, 8);              /* with a wire, and power for rumble */
    }
}

/* GCFILL_QUIT=1: Z and Start held for two seconds, on any controller, ends the game */
static int quit;

int gcfill_held(const uint8_t *report, int64_t ms, int64_t since[SLOTS]) {           /* since: 0 while the two are not down */
    int yes = 0;
    for (int s = 0; s < SLOTS; s++) {
        if (!(report[1 + 9 * s] & 0x30) || (report[3 + 9 * s] & 3) != 3) since[s] = 0;
        else if (!since[s]) since[s] = ms;
        else if (ms - since[s] >= 2000) yes = 1;
    }
    return yes;
}

static void announce(void) {                              /* GCFILL_QUIT_FILE: written when the game is about to close, for whoever watches it */
    const char *path = getenv("GCFILL_QUIT_FILE"); int fd = path && *path ? open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0644) : -1;
    if (fd >= 0) { if (write(fd, "quit\n", 5) < 0) {} close(fd); }
}

/* ---- two threads: one finds the pads, which can take half a second, the other only reads them */

static int to_reader = -1, to_finder = -1;
static void call(int who) { uint64_t one = 1; if (write(who, &one, 8) < 0) return; }

static int has(const unsigned long *bits, int n) { return bits[n / (8 * sizeof *bits)] >> n % (8 * sizeof *bits) & 1; }

/* Is it a gamepad with two sticks? Not a guitar, a keyboard or a mouse, and not what another program makes of the adapter itself. Fills in where this one has what: most drivers have the
   right stick on RX and RY and the triggers on Z and RZ; some have the stick on Z and RZ and the triggers on BRAKE and GAS; and
   triggers can be mere buttons */
static int is_pad(int fd, struct pad *p) {
    unsigned long key[KEY_MAX / (8 * sizeof(long)) + 1] = { 0 }, abs[ABS_MAX / (8 * sizeof(long)) + 1] = { 0 }; char name[128] = ""; struct input_id id = { 0 };
    ioctl(fd, EVIOCGBIT(EV_KEY, sizeof key), key); ioctl(fd, EVIOCGBIT(EV_ABS, sizeof abs), abs); ioctl(fd, EVIOCGNAME(sizeof name - 1), name); ioctl(fd, EVIOCGID, &id);
    int usual = has(abs, ABS_RX) && has(abs, ABS_RY), other = !usual && has(abs, ABS_Z) && has(abs, ABS_RZ);
    int code[6] = { ABS_X, ABS_Y, usual ? ABS_RX : ABS_Z, usual ? ABS_RY : ABS_RZ, usual ? ABS_Z : ABS_BRAKE, usual ? ABS_RZ : ABS_GAS };
    if (!has(key, BTN_SOUTH) || !has(key, BTN_START) || !has(abs, ABS_X) || !has(abs, ABS_Y) || !(usual || other) || strcasestr(name, "x-plorer") || strcasestr(name, "guitar") || strcasestr(name, "gamecube adapter")) return 0;
    for (int i = 0; i < 6; i++) p->code[i] = has(abs, code[i]) && ioctl(fd, EVIOCGABS(code[i]), &p->abs[i]) >= 0 && p->abs[i].maximum > p->abs[i].minimum ? code[i] : -1;
    p->swapped = id.vendor != 0x054c && id.vendor != 0x057e;          /* Sony and Nintendo call the top button NORTH, all others the left one */
    return 1;
}

static void read_state(struct pad *p) {                   /* the kernel's own state, not a sum of changes: nothing can get lost */
    const int code[8] = { BTN_EAST, BTN_SOUTH, p->swapped ? BTN_WEST : BTN_NORTH, p->swapped ? BTN_NORTH : BTN_WEST, BTN_TL, BTN_TR, BTN_START, BTN_SELECT };
    unsigned long key[KEY_MAX / (8 * sizeof(long)) + 1] = { 0 }; double axis[6]; unsigned keys = 0; struct input_absinfo hx = { 0 }, hy = { 0 }, a;
    if (ioctl(p->fd, EVIOCGKEY(sizeof key), key) < 0) return;
    for (int i = 0; i < 8; i++) keys |= (unsigned)has(key, code[i]) << i;
    for (int i = 0; i < 6; i++) {
        if (p->code[i] >= 0 && ioctl(p->fd, EVIOCGABS(p->code[i]), &a) >= 0) axis[i] = part(&p->abs[i], a.value);
        else axis[i] = i < 4 ? 0 : has(key, i == 4 ? BTN_TL2 : BTN_TR2) ? 1 : -1;
    }
    ioctl(p->fd, EVIOCGABS(ABS_HAT0X), &hx); ioctl(p->fd, EVIOCGABS(ABS_HAT0Y), &hy);
    hx.value += has(key, BTN_DPAD_RIGHT) - has(key, BTN_DPAD_LEFT); hy.value += has(key, BTN_DPAD_DOWN) - has(key, BTN_DPAD_UP);
    atomic_store(&p->now, gcfill_bytes(keys, axis, hx.value, hy.value));
}

static void look(void) {                                  /* new pads; at the start all, in the kernel's order */
    static int count; struct dirent **list; int n = scandir("/dev/input", &list, NULL, versionsort);
    for (int i = 0; i < n; i++) {
        int number, known = 0, fd; char path[300]; struct pad *p = NULL;
        if (sscanf(list[i]->d_name, "event%d", &number) == 1) {
            for (int k = 0; k < MOST; k++) { if (atomic_load(&pads[k].state) != FREE) known |= pads[k].number == number; else if (!p) p = &pads[k]; }
            snprintf(path, sizeof path, "/dev/input/%s", list[i]->d_name);
            if (!known && p && (fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC)) >= 0) {
                if (is_pad(fd, p)) {
                    p->fd = fd; p->number = number; read_state(p);
                    atomic_store(&p->here, ++count); atomic_store(&p->state, PLAYS); call(to_reader);       /* in this order: from PLAYS on it is the reader's */
                } else close(fd);
            }
        }
        free(list[i]);
    }
    if (n >= 0) free(list);
}

static void *find(void *none) {
    int news = inotify_init1(IN_NONBLOCK | IN_CLOEXEC); char skip[4096]; (void)none;
    inotify_add_watch(news, "/dev/input", IN_CREATE | IN_ATTRIB);                 /* ATTRIB: its rights come a moment after the file */
    for (look();;) {
        struct pollfd f[2] = { { news, POLLIN, 0 }, { to_finder, POLLIN, 0 } }; uint64_t n;
        if (poll(f, 2, -1) < 0) { usleep(100000); continue; }
        if (f[1].revents && read(to_finder, &n, 8) > 0)
            for (int k = 0; k < MOST; k++) if (atomic_load(&pads[k].state) == LEFT) { close(pads[k].fd); atomic_store(&pads[k].state, FREE); }
        if (f[0].revents) {
            while (read(news, skip, sizeof skip) > 0) continue;
            look();
        }
    }
    return NULL;
}

static void *watch(void *none) {
    (void)none;
    for (;;) {
        struct pollfd f[MOST + 1]; struct input_event e[32]; int which[MOST + 1], n = 1, r; uint64_t x;
        f[0] = (struct pollfd){ to_reader, POLLIN, 0 };
        for (int k = 0; k < MOST; k++) if (atomic_load(&pads[k].state) == PLAYS) { which[n] = k; f[n++] = (struct pollfd){ pads[k].fd, POLLIN, 0 }; }
        if (poll(f, n, -1) < 0) { usleep(1000); continue; }
        if (f[0].revents && read(to_reader, &x, 8) < 0) continue;
        for (int i = 1; i < n; i++) if (f[i].revents) {
            struct pad *p = &pads[which[i]];
            while ((r = read(p->fd, e, sizeof e)) > 0) continue;
            if (r == 0 || (errno != EAGAIN && errno != EINTR)) { atomic_store(&p->here, 0); atomic_store(&p->now, rest()); atomic_store(&p->state, LEFT); call(to_finder); }
            else read_state(p);
        }
    }
    return NULL;
}

static void start(void) {
    pthread_t t; const char *swap = getenv("GCFILL_SWAP_AB"); swap_ab = swap && *swap == '1';
    const char *q = getenv("GCFILL_QUIT"); quit = q && *q == '1';
    for (int k = 0; k < MOST; k++) atomic_store(&pads[k].now, rest());
    to_reader = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC); to_finder = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC);
    if (pthread_create(&t, NULL, watch, NULL) == 0) pthread_detach(t);
    if (pthread_create(&t, NULL, find, NULL) == 0) pthread_detach(t);
}

/* ---- in the place of libusb's own */

int libusb_interrupt_transfer(void *device, unsigned char end, unsigned char *data, int length, int *done, unsigned int timeout) {
    static int (*_Atomic real)(void *, unsigned char, unsigned char *, int, int *, unsigned int); static pthread_once_t once = PTHREAD_ONCE_INIT;
    int (*call)(void *, unsigned char, unsigned char *, int, int *, unsigned int) = atomic_load(&real), code, here[MOST]; uint64_t now[MOST];
    if (!call) { call = (int (*)(void *, unsigned char, unsigned char *, int, int *, unsigned int))dlsym(RTLD_NEXT, "libusb_interrupt_transfer"); if (!call) return -99; atomic_store(&real, call); }
    code = call(device, end, data, length, done, timeout);
    if (code == 0 && end & 0x80 && done && *done == SIZE && length >= SIZE && data[0] == 0x21) {           /* only the adapter's report; one thread reads it */
        pthread_once(&once, start);
        for (int k = 0; k < MOST; k++) { here[k] = atomic_load(&pads[k].here); now[k] = atomic_load(&pads[k].now); }
        struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); int64_t ms = t.tv_sec * 1000LL + t.tv_nsec / 1000000 + 1;
        gcfill_merge(data, here, now, seats, ms);
        if (quit) {
            static int64_t since[SLOTS], asked; static int sent;
            if (!asked && gcfill_held(data, ms, since)) { asked = ms; announce(); }
            else if (asked && !sent && ms - asked >= 200) { sent = 1; kill(getpid(), SIGTERM); }       /* time to take a last picture */
            else if (asked && ms - asked > 4000) _exit(0);                    /* still here: the first process of a container does not get the signal */
        }
    }
    return code;
}
