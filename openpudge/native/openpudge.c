// libopenpudge.so - OpenPudge asset interposer
//
// Loaded by GameActivity BEFORE libUnreal.so. It redirects the game's
// main.obb.png access to /data/data/com.Ikrut.PudgeWars/files/openpudge/active.obb.png
// (built by the OpenPudge hub with the enabled plugins applied).
//
// Works two ways:
//   1. Symbol interposition (our exported AAsset* functions win because this
//      library is loaded first in the classloader namespace).
//   2. A background thread finds libUnreal.so and rewrites its GOT slots for
//      the AAsset* imports to point at our functions (works even if the
//      dynamic linker had already bound them to libandroid.so).

#define _GNU_SOURCE
#include <dlfcn.h>
#include <elf.h>
#include <errno.h>
#include <fcntl.h>
#include <link.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <android/log.h>

#define TAG "OpenPudge"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, TAG, __VA_ARGS__)
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, TAG, __VA_ARGS__)

#define OBB_PATH_1 "/data/data/com.Ikrut.PudgeWars/files/openpudge/active.obb.png"
#define OBB_PATH_2 "/data/user/0/com.Ikrut.PudgeWars/files/openpudge/active.obb.png"

extern void *AAssetManager_open(void *mgr, const char *filename, int mode);
extern const void *AAsset_getBuffer(void *asset);
extern long AAsset_getLength(void *asset);
extern long long AAsset_getLength64(void *asset);
extern void AAsset_close(void *asset);
extern int AAsset_openFileDescriptor(void *asset, long *outStart, long *outLength);
extern int AAsset_openFileDescriptor64(void *asset, long long *outStart, long long *outLength);
extern int AAsset_read(void *asset, void *buf, size_t count);
extern long AAsset_seek(void *asset, long offset, int whence);
extern long long AAsset_seek64(void *asset, long long offset, int whence);
extern long AAsset_getRemainingLength(void *asset);

// ----------------------------------------------------------------------------
// Real libandroid functions
// ----------------------------------------------------------------------------
static void *g_android = NULL;
static void *(*real_AAssetManager_open)(void *, const char *, int);
static const void *(*real_AAsset_getBuffer)(void *);
static long (*real_AAsset_getLength)(void *);
static long long (*real_AAsset_getLength64)(void *);
static void (*real_AAsset_close)(void *);
static int (*real_AAsset_openFileDescriptor)(void *, long *, long *);
static int (*real_AAsset_openFileDescriptor64)(void *, long long *, long long *);
static int (*real_AAsset_read)(void *, void *, size_t);
static long (*real_AAsset_seek)(void *, long, int);
static long long (*real_AAsset_seek64)(void *, long long, int);
static long (*real_AAsset_getRemainingLength)(void *);
static int g_ready = 0;

static void resolve_real(void) {
    if (g_ready) return;
    void *h = dlopen("libandroid.so", RTLD_NOW | RTLD_LOCAL);
    if (!h) h = RTLD_NEXT;
    real_AAssetManager_open = dlsym(h, "AAssetManager_open");
    real_AAsset_getBuffer = dlsym(h, "AAsset_getBuffer");
    real_AAsset_getLength = dlsym(h, "AAsset_getLength");
    real_AAsset_getLength64 = dlsym(h, "AAsset_getLength64");
    real_AAsset_close = dlsym(h, "AAsset_close");
    real_AAsset_openFileDescriptor = dlsym(h, "AAsset_openFileDescriptor");
    real_AAsset_openFileDescriptor64 = dlsym(h, "AAsset_openFileDescriptor64");
    real_AAsset_read = dlsym(h, "AAsset_read");
    real_AAsset_seek = dlsym(h, "AAsset_seek");
    real_AAsset_seek64 = dlsym(h, "AAsset_seek64");
    real_AAsset_getRemainingLength = dlsym(h, "AAsset_getRemainingLength");
    g_ready = 1;
}

// ----------------------------------------------------------------------------
// Fake AAsset backed by a regular file
// ----------------------------------------------------------------------------
#define FAKE_MAGIC 0x4F50444Au  // "OPDJ"

typedef struct {
    uint32_t magic;
    int fd;
    long long length;
    void *map;
    long long pos;
    char path[256];
} FakeAsset;

static int open_obb_file(char *out_path, size_t out_sz) {
    const char *paths[2] = { OBB_PATH_1, OBB_PATH_2 };
    for (int i = 0; i < 2; i++) {
        int fd = open(paths[i], O_RDONLY | O_CLOEXEC);
        if (fd >= 0) {
            close(fd);
            snprintf(out_path, out_sz, "%s", paths[i]);
            return 0;
        }
    }
    return -1;
}

static FakeAsset *fake_open(const char *path) {
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return NULL;
    struct stat st;
    if (fstat(fd, &st) != 0) { close(fd); return NULL; }
    FakeAsset *a = calloc(1, sizeof(FakeAsset));
    if (!a) { close(fd); return NULL; }
    a->magic = FAKE_MAGIC;
    a->fd = fd;
    a->length = st.st_size;
    a->pos = 0;
    snprintf(a->path, sizeof(a->path), "%s", path);
    return a;
}

static void fake_close(FakeAsset *a) {
    if (!a) return;
    if (a->map && a->map != MAP_FAILED) munmap(a->map, (size_t)a->length);
    if (a->fd >= 0) close(a->fd);
    a->magic = 0;
    free(a);
}

static int is_fake(void *asset) {
    if (!asset) return 0;
    FakeAsset *a = (FakeAsset *)asset;
    // Reading magic of a real AAsset is not safe in general (different layout),
    // so we keep a small registry of our own pointers instead.
    return 0;
}

// Registry of fake assets (real assets are never freed by us)
#define MAX_FAKE 64
static pthread_mutex_t g_fake_lock = PTHREAD_MUTEX_INITIALIZER;
static FakeAsset *g_fakes[MAX_FAKE];

static void reg_fake(FakeAsset *a) {
    pthread_mutex_lock(&g_fake_lock);
    for (int i = 0; i < MAX_FAKE; i++) if (!g_fakes[i]) { g_fakes[i] = a; break; }
    pthread_mutex_unlock(&g_fake_lock);
}
static int unreg_fake(void *p) {
    int found = 0;
    pthread_mutex_lock(&g_fake_lock);
    for (int i = 0; i < MAX_FAKE; i++) if ((void *)g_fakes[i] == p) { g_fakes[i] = NULL; found = 1; break; }
    pthread_mutex_unlock(&g_fake_lock);
    return found;
}
static int is_fake_ptr(void *p) {
    int found = 0;
    pthread_mutex_lock(&g_fake_lock);
    for (int i = 0; i < MAX_FAKE; i++) if ((void *)g_fakes[i] == p) { found = 1; break; }
    pthread_mutex_unlock(&g_fake_lock);
    return found;
}

static FakeAsset *find_fake(void *asset) {
    FakeAsset *res = NULL;
    pthread_mutex_lock(&g_fake_lock);
    for (int i = 0; i < MAX_FAKE; i++) if ((void *)g_fakes[i] == asset) { res = g_fakes[i]; break; }
    pthread_mutex_unlock(&g_fake_lock);
    return res;
}

// ----------------------------------------------------------------------------
// Interposed API
// ----------------------------------------------------------------------------
__attribute__((visibility("default")))
void *AAssetManager_open(void *mgr, const char *filename, int mode) {
    resolve_real();
    if (filename) {
        const char *base = strrchr(filename, '/');
        base = base ? base + 1 : filename;
        if (strstr(base, "main.obb.png") && !strstr(base, "patch.")) {
            char path[256];
            if (open_obb_file(path, sizeof(path)) == 0) {
                FakeAsset *a = fake_open(path);
                if (a) {
                    reg_fake(a);
                    LOGI("serving %s from %s (%lld bytes)", filename, path, a->length);
                    return a;
                }
            }
        }
    }
    if (real_AAssetManager_open) return real_AAssetManager_open(mgr, filename, mode);
    return NULL;
}

__attribute__((visibility("default")))
const void *AAsset_getBuffer(void *asset) {
    resolve_real();
    FakeAsset *a = find_fake(asset);
    if (a) {
        if (!a->map) {
            void *m = mmap(NULL, (size_t)a->length, PROT_READ, MAP_PRIVATE, a->fd, 0);
            if (m == MAP_FAILED) {
                // fallback: read into heap
                void *buf = malloc((size_t)a->length);
                if (buf) {
                    ssize_t r = pread(a->fd, buf, (size_t)a->length, 0);
                    if (r < 0) { free(buf); buf = NULL; }
                }
                a->map = buf;
            } else {
                a->map = m;
            }
        }
        return a->map;
    }
    return real_AAsset_getBuffer ? real_AAsset_getBuffer(asset) : NULL;
}

__attribute__((visibility("default")))
long long AAsset_getLength64(void *asset) {
    resolve_real();
    FakeAsset *a = find_fake(asset);
    if (a) return a->length;
    if (real_AAsset_getLength64) return real_AAsset_getLength64(asset);
    return real_AAsset_getLength ? real_AAsset_getLength(asset) : 0;
}

__attribute__((visibility("default")))
long AAsset_getLength(void *asset) {
    return (long)AAsset_getLength64(asset);
}

__attribute__((visibility("default")))
void AAsset_close(void *asset) {
    resolve_real();
    FakeAsset *a = find_fake(asset);
    if (a) {
        unreg_fake(asset);
        fake_close(a);
        return;
    }
    if (real_AAsset_close) real_AAsset_close(asset);
}

static int fake_openfd(void *asset, long long *start, long long *length) {
    FakeAsset *a = find_fake(asset);
    if (!a) return -1;
    int fd = fcntl(a->fd, F_DUPFD_CLOEXEC, 0);
    if (fd < 0) return -1;
    if (start) *start = 0;
    if (length) *length = a->length;
    return fd;
}

__attribute__((visibility("default")))
int AAsset_openFileDescriptor(void *asset, long *outStart, long *outLength) {
    resolve_real();
    if (find_fake(asset)) {
        long long s = 0, l = 0;
        int fd = fake_openfd(asset, &s, &l);
        if (outStart) *outStart = (long)s;
        if (outLength) *outLength = (long)l;
        return fd;
    }
    return real_AAsset_openFileDescriptor ? real_AAsset_openFileDescriptor(asset, outStart, outLength) : -1;
}

__attribute__((visibility("default")))
int AAsset_openFileDescriptor64(void *asset, long long *outStart, long long *outLength) {
    resolve_real();
    if (find_fake(asset)) {
        return fake_openfd(asset, outStart, outLength);
    }
    if (real_AAsset_openFileDescriptor64) return real_AAsset_openFileDescriptor64(asset, outStart, outLength);
    if (real_AAsset_openFileDescriptor) {
        long s = 0, l = 0;
        int fd = real_AAsset_openFileDescriptor(asset, &s, &l);
        if (outStart) *outStart = s;
        if (outLength) *outLength = l;
        return fd;
    }
    return -1;
}

__attribute__((visibility("default")))
int AAsset_read(void *asset, void *buf, size_t count) {
    resolve_real();
    FakeAsset *a = find_fake(asset);
    if (a) {
        if (a->pos >= a->length) return 0;
        if ((long long)count > a->length - a->pos) count = (size_t)(a->length - a->pos);
        ssize_t r = pread(a->fd, buf, count, (off_t)a->pos);
        if (r > 0) a->pos += r;
        return (int)r;
    }
    return real_AAsset_read ? real_AAsset_read(asset, buf, count) : -1;
}

__attribute__((visibility("default")))
long long AAsset_seek64(void *asset, long long offset, int whence) {
    resolve_real();
    FakeAsset *a = find_fake(asset);
    if (a) {
        long long np = offset;
        if (whence == SEEK_CUR) np = a->pos + offset;
        else if (whence == SEEK_END) np = a->length + offset;
        if (np < 0) np = 0;
        if (np > a->length) np = a->length;
        a->pos = np;
        return np;
    }
    if (real_AAsset_seek64) return real_AAsset_seek64(asset, offset, whence);
    return -1;
}

__attribute__((visibility("default")))
long AAsset_seek(void *asset, long offset, int whence) {
    return (long)AAsset_seek64(asset, offset, whence);
}

__attribute__((visibility("default")))
long AAsset_getRemainingLength(void *asset) {
    resolve_real();
    FakeAsset *a = find_fake(asset);
    if (a) return (long)(a->length - a->pos);
    return real_AAsset_getRemainingLength ? real_AAsset_getRemainingLength(asset) : 0;
}

// ----------------------------------------------------------------------------
// GOT patching for libUnreal.so (guaranteed hook even without interposition)
// ----------------------------------------------------------------------------
struct patch_name { const char *name; void *addr; int patched; };
static struct patch_name g_patches[] = {
    { "AAssetManager_open", (void *)AAssetManager_open, 0 },
    { "AAsset_getBuffer", (void *)AAsset_getBuffer, 0 },
    { "AAsset_getLength", (void *)AAsset_getLength, 0 },
    { "AAsset_getLength64", (void *)AAsset_getLength64, 0 },
    { "AAsset_close", (void *)AAsset_close, 0 },
    { "AAsset_openFileDescriptor", (void *)AAsset_openFileDescriptor, 0 },
    { "AAsset_openFileDescriptor64", (void *)AAsset_openFileDescriptor64, 0 },
    { "AAsset_read", (void *)AAsset_read, 0 },
    { "AAsset_seek", (void *)AAsset_seek, 0 },
    { "AAsset_seek64", (void *)AAsset_seek64, 0 },
    { "AAsset_getRemainingLength", (void *)AAsset_getRemainingLength, 0 },
};

static void patch_rela_table(uint8_t *base, Elf64_Rela *rela, size_t count, const char *strtab, const Elf64_Sym *symtab) {
    for (size_t i = 0; i < count; i++) {
        unsigned type = ELF64_R_TYPE(rela[i].r_info);
        if (type != R_AARCH64_JUMP_SLOT && type != R_AARCH64_GLOB_DAT) continue;
        unsigned sym = ELF64_R_SYM(rela[i].r_info);
        if (!sym) continue;
        const char *name = strtab + symtab[sym].st_name;
        if (!name) continue;
        for (size_t p = 0; p < sizeof(g_patches)/sizeof(g_patches[0]); p++) {
            if (strcmp(name, g_patches[p].name) == 0) {
                void **slot = (void **)(base + rela[i].r_offset);
                uintptr_t page = (uintptr_t)slot & ~(uintptr_t)(getpagesize() - 1);
                if (mprotect((void *)page, getpagesize(), PROT_READ | PROT_WRITE) == 0) {
                    *slot = g_patches[p].addr;
                    __builtin___clear_cache((char *)slot, (char *)slot + sizeof(void *));
                    g_patches[p].patched = 1;
                } else {
                    LOGE("mprotect failed for %s: %s", name, strerror(errno));
                }
            }
        }
    }
}

static int patch_libunreal_cb(struct dl_phdr_info *info, size_t size, void *data) {
    (void)size; (void)data;
    if (!info->dlpi_name || !strstr(info->dlpi_name, "libUnreal.so")) return 0;
    uintptr_t base = info->dlpi_addr;
    const Elf64_Dyn *dyn = NULL;
    for (int i = 0; i < info->dlpi_phnum; i++) {
        if (info->dlpi_phdr[i].p_type == PT_DYNAMIC) {
            dyn = (const Elf64_Dyn *)(base + info->dlpi_phdr[i].p_vaddr);
            break;
        }
    }
    if (!dyn) return 1;
    const Elf64_Sym *symtab = NULL;
    const char *strtab = NULL;
    Elf64_Rela *jmprel = NULL, *rela = NULL;
    size_t pltrelsz = 0, relasz = 0, relaent = sizeof(Elf64_Rela);
    long pltrel = DT_RELA;
    for (const Elf64_Dyn *d = dyn; d->d_tag != DT_NULL; d++) {
        switch (d->d_tag) {
            case DT_SYMTAB: symtab = (const Elf64_Sym *)(base + d->d_un.d_ptr); break;
            case DT_STRTAB: strtab = (const char *)(base + d->d_un.d_ptr); break;
            case DT_JMPREL: jmprel = (Elf64_Rela *)(base + d->d_un.d_ptr); break;
            case DT_PLTRELSZ: pltrelsz = d->d_un.d_val; break;
            case DT_PLTREL: pltrel = d->d_un.d_val; break;
            case DT_RELA: rela = (Elf64_Rela *)(base + d->d_un.d_ptr); break;
            case DT_RELASZ: relasz = d->d_un.d_val; break;
            case DT_RELAENT: relaent = d->d_un.d_val; break;
            default: break;
        }
    }
    if (symtab && strtab) {
        if (jmprel && pltrel == DT_RELA && pltrelsz) {
            patch_rela_table((uint8_t *)base, jmprel, pltrelsz / sizeof(Elf64_Rela), strtab, symtab);
        }
        if (rela && relasz) {
            patch_rela_table((uint8_t *)base, rela, relasz / relaent, strtab, symtab);
        }
        int total = 0, done = 0;
        for (size_t p = 0; p < sizeof(g_patches)/sizeof(g_patches[0]); p++) { total++; done += g_patches[p].patched; }
        LOGI("libUnreal.so @%p: patched %d/%d AAsset GOT entries", (void *)base, done, total);
    }
    return 1;
}

static void *patch_thread(void *arg) {
    (void)arg;
    for (int i = 0; i < 600; i++) { // up to ~60s
        int found = 0;
        // check if libUnreal is already loaded
        FILE *f = fopen("/proc/self/maps", "r");
        if (f) {
            char line[512];
            while (fgets(line, sizeof(line), f)) {
                if (strstr(line, "libUnreal.so")) { found = 1; break; }
            }
            fclose(f);
        }
        if (found) {
            usleep(50000);
            dl_iterate_phdr(patch_libunreal_cb, NULL);
            break;
        }
        usleep(100000);
    }
    return NULL;
}

__attribute__((constructor))
static void openpudge_init(void) {
    resolve_real();
    LOGI("libopenpudge loaded");
    pthread_t t;
    if (pthread_create(&t, NULL, patch_thread, NULL) == 0) {
        pthread_detach(t);
    }
}
