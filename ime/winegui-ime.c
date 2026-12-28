/*
 * winegui-ime - keeps typed keys and input method text in order for Windows programs under Wine
 *
 * Wine GUI preloads this library into Wine. Without it, input methods that type straight into the
 * program (Ngó Sen's "Gõ Sen", Lotus, Bamboo, ...) lose or swap letters as soon as the program is a
 * little busy, because of two separate bugs:
 *
 *  1. libX11 puts every key and every text that the input method hands back at the *head* of its
 *     event queue, and has room to remember only one of them. When two arrive together they come out
 *     in reverse order, and the forgotten one goes through the input method a second time. Any call
 *     that waits for the input method can do this, even the one Wine makes for every caret move.
 *
 *  2. Wine posts input method text as a window message but queues keys as hardware input, and a
 *     program always gets posted messages first. Text sent after a Backspace is inserted before it,
 *     and the Backspace then erases the new letter.
 *
 * Here, whatever libX11 puts back is taken off its queue again and handed to Wine in the order it
 * came. Text that is not part of a composition is typed as Unicode key input, the way UniKey does it
 * on Windows, so it waits in the same queue as the keys around it. Compositions (underlined text, all
 * Chinese, Japanese and Korean input methods) keep Wine's own path; there, new input waits until the
 * program has taken the keys before it.
 *
 * Only public Xlib calls and three win32u functions are used, so one build serves every Wine version
 * since 9.0, and it does nothing in processes that are not Wine.
 *
 *   gcc [-m32] -O2 -Wall -shared -fPIC -pthread -o libwinegui-ime.so winegui-ime.c
 *   LD_PRELOAD=/path/libwinegui-ime.so XMODIFIERS=@im=fcitx wine program.exe
 *
 * WINEGUI_IME=0 turns it off, WINEGUI_IME=debug prints what it does.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <link.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <wchar.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>

typedef Bool (*predicate_t)( Display *, XEvent *, XPointer );
typedef int (*xic_proc)( XIC, XPointer, XPointer );

/* the part of INPUT (winuser.h) that is needed here, with the padding of its largest member */
struct input
{
    unsigned int type;
    union
    {
        struct { unsigned short vk, scan; unsigned int flags, time; uintptr_t extra; } key;
        struct { int dx, dy; unsigned int data, flags, time; uintptr_t extra; } mouse;
    } u;
};
enum { INPUT_KEYBOARD = 1, KEYEVENTF_KEYUP = 2, KEYEVENTF_UNICODE = 4 };

/* a key or a text that came back from the input method */
struct item
{
    struct item *next;
    XEvent       event;
    char        *text;  /* committed text in the locale's encoding, NULL for keys */
};

struct context
{
    struct context *next;
    XIC             ic;
    Window          window;
};

/* Wine opens one X connection per thread, so all state belongs to a thread. */
static __thread struct item    *ready;          /* oldest first */
static __thread struct item    *delivered;      /* texts that Wine has yet to look up */
static __thread int             delivering;     /* the next event to filter came from the ready list */
static __thread int             stored;         /* Wine holds on to the last event, to merge it with the next */
static __thread struct context *contexts;
static __thread int             composing, composition_used;
static __thread int             asking;         /* inside a win32u call that may look for X events */
static __thread int64_t         held_since;

static unsigned int (*send_input)( unsigned int count, struct input *input, int size );
static int (*get_input_state)( void );               /* up to Wine 10 */
static uintptr_t (*get_thread_state)( int class );   /* since Wine 11 */
static int debug;

static int64_t now_ms(void);
#define TRACE(...) do { if (debug) { fprintf( stderr, "%lld winegui-ime: ", (long long)now_ms() % 1000000 ); fprintf( stderr, __VA_ARGS__ ); } } while (0)

static void *x11_symbol( const char *name )
{
    static void *x11;
    void *ret = dlsym( RTLD_NEXT, name );

    /* winex11.so brings its own libX11, which is not in the global scope */
    if (!ret && (x11 || (x11 = dlopen( "libX11.so.6", RTLD_LAZY )))) ret = dlsym( x11, name );
    if (!ret)
    {
        fprintf( stderr, "winegui-ime: %s is missing from libX11\n", name );
        abort();
    }
    return ret;
}
#define REAL(name) static typeof(name) *real_##name; if (!real_##name) real_##name = x11_symbol( #name )

/* Whether this is a Wine process that offers what is needed. */
static int active(void)
{
    static int state;
    const char *env;
    void *win32u;

    if (state) return state > 0;
    if (!(win32u = dlopen( "win32u.so", RTLD_LAZY | RTLD_NOLOAD ))) return 0;
    env = getenv( "WINEGUI_IME" );
    debug = env && !strcmp( env, "debug" );
    send_input = dlsym( win32u, "NtUserSendInput" );
    get_input_state = dlsym( win32u, "NtUserGetInputState" );
    get_thread_state = dlsym( win32u, "NtUserGetThreadState" );
    state = send_input && !(env && !strcmp( env, "0" )) ? 1 : -1;
    TRACE( "%s\n", state > 0 ? "active" : "off" );
    return state > 0;
}

static int64_t now_ms(void)
{
    struct timespec ts;

    clock_gettime( CLOCK_MONOTONIC, &ts );
    return ts.tv_sec * 1000LL + ts.tv_nsec / 1000000;
}

/* ---------------------------------------------------------------- committed text */

static int find_fifo( struct dl_phdr_info *info, size_t size, void *arg )
{
    static const char marker[] = "The key event is already fabricated";
    int i;

    if (!info->dlpi_name || !strstr( info->dlpi_name, "libX11.so" )) return 0;
    for (i = 0; i < info->dlpi_phnum; i++)
        if (info->dlpi_phdr[i].p_type == PT_LOAD && !(info->dlpi_phdr[i].p_flags & PF_W) && (info->dlpi_phdr[i].p_flags & PF_R) &&
            memmem( (char *)info->dlpi_addr + info->dlpi_phdr[i].p_vaddr, info->dlpi_phdr[i].p_filesz, marker, sizeof(marker) - 1 ))
            *(int *)arg = 1;
    return 1;
}

/* When several texts wait, libX11 up to 1.8.7 gives out the newest first, and since 1.8.10 the oldest. */
static int oldest_text_first(void)
{
    static int ret = -1;

    if (ret < 0)
    {
        int found = 0;
        dl_iterate_phdr( find_fifo, &found );
        ret = found;
    }
    return ret;
}

static void read_text( struct item *item )
{
    REAL(XmbLookupString);
    struct context *context;
    char buffer[256], *text = buffer;
    Status status = XLookupNone;
    KeySym keysym;
    int len;

    for (context = contexts; context; context = context->next)
        if (context->window == item->event.xkey.window) break;
    if (!context) return;

    len = real_XmbLookupString( context->ic, &item->event.xkey, buffer, sizeof(buffer), &keysym, &status );
    if (status == XBufferOverflow)
    {
        if (!(text = malloc( len ))) return;
        len = real_XmbLookupString( context->ic, &item->event.xkey, text, len, &keysym, &status );
    }
    if ((status == XLookupChars || status == XLookupBoth) && len > 0) item->text = strndup( text, len );
    if (text != buffer) free( text );
}

/* Types text the way Vietnamese input methods do it on Windows. */
static void type_text( const char *text )
{
    size_t i, count = 0, len = strlen( text );
    struct input *input = calloc( len * 4, sizeof(*input) );  /* at most two UTF-16 units, each down and up */
    mbstate_t state = {0};

    if (!input) return;
    TRACE( "type \"%s\"\n", text );
    while (*text)
    {
        unsigned short units[2];
        unsigned int unit_count = 1;
        wchar_t ch;
        size_t used = mbrtowc( &ch, text, len, &state );

        if (!used || used > len) break;
        text += used;
        len -= used;
        if (ch == '\n') ch = '\r';
        if (ch >= 0x10000)
        {
            units[0] = 0xd800 + ((ch - 0x10000) >> 10);
            units[1] = 0xdc00 + ((ch - 0x10000) & 0x3ff);
            unit_count = 2;
        }
        else units[0] = ch;
        for (i = 0; i < unit_count * 2; i++)
        {
            input[count].type = INPUT_KEYBOARD;
            input[count].u.key.scan = units[i / 2];
            input[count++].u.key.flags = KEYEVENTF_UNICODE | (i & 1 ? KEYEVENTF_KEYUP : 0);
        }
    }
    asking++;
    if (count) send_input( count, input, sizeof(*input) );
    asking--;
    free( input );
}

/* ---------------------------------------------------------------- the event queue */

#define MARK 0x57475549  /* "WGUI" */

static Bool take_first( Display *display, XEvent *event, XPointer arg )
{
    return True;
}

static int is_mark( const XEvent *event )
{
    return event->type == ClientMessage && !event->xclient.message_type && event->xclient.data.l[0] == MARK;
}

static void free_item( struct item *item )
{
    if (!item) return;
    free( item->text );
    free( item );
}

/* Moves what libX11 put in front of the mark to the end of the ready list, oldest first. */
static void collect( Display *display )
{
    REAL(XCheckIfEvent);
    REAL(XFilterEvent);
    REAL(XPutBackEvent);
    struct item *batch = NULL, *others = NULL, *item, **tail;
    const int oldest_first = oldest_text_first();
    int state_cleared = 0;
    XEvent event;

    while (real_XCheckIfEvent( display, &event, take_first, NULL ) && !is_mark( &event ))
    {
        if (!(item = calloc( 1, sizeof(*item) ))) break;
        item->event = event;
        if (event.type != KeyPress && event.type != KeyRelease)  /* part of the protocol, libX11 wants it back */
        {
            item->next = others;
            others = item;
            continue;
        }
        if (!state_cleared)
        {
            /* libX11 now expects its last event to pass the filter once more */
            state_cleared = 1;
            if (real_XFilterEvent( &event, None ))
            {
                free( item );
                continue;
            }
        }
        if (event.type == KeyPress && !event.xkey.keycode && !oldest_first) read_text( item );
        item->next = batch;  /* the newest is at the head of the queue */
        batch = item;
    }
    while ((item = others))
    {
        others = item->next;
        real_XPutBackEvent( display, &item->event );
        free( item );
    }
    for (item = batch; item; item = item->next)
    {
        if (item->event.type == KeyPress && !item->event.xkey.keycode && oldest_first) read_text( item );
        TRACE( "got %s keycode %u state %#x%s%s\n", item->event.type == KeyPress ? "press" : "release",
               item->event.xkey.keycode, item->event.xkey.state, item->text ? " text " : "", item->text ? item->text : "" );
    }
    for (tail = &ready; *tail; tail = &(*tail)->next) ;
    *tail = batch;
}

/* Goes before every libX11 call that may read what the input method sent; collect() goes after it. */
static void put_mark( Display *display )
{
    REAL(XPutBackEvent);
    XEvent mark = {0};

    mark.xclient.type = ClientMessage;
    mark.xclient.display = display;
    mark.xclient.format = 32;
    mark.xclient.data.l[0] = MARK;
    real_XPutBackEvent( display, &mark );
}

/* Wine only looks at the queue when its X connection has something to read, so whenever something is
 * held back an event must come in later. That it takes a moment is as it should be, the program gets
 * to handle the keys it has. But one event is not enough: any request that a busy program sends to
 * the X server also reads what has come in, and Wine never notices. So a thread with a connection of
 * its own rings until Wine is back. */
struct bell
{
    struct bell *next;
    Window       window;    /* None: nobody waits */
    int          rings;     /* how often to try, in case the window or its thread is gone */
};

static pthread_mutex_t bell_mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t  bell_cond = PTHREAD_COND_INITIALIZER;
static struct bell    *bells;
static char           *bell_display;
static __thread struct bell *bell;

static void ring( Display *display, Window window )
{
    REAL(XSendEvent);
    REAL(XFlush);
    XEvent event = {0};

    event.xclient.type = ClientMessage;
    event.xclient.window = window;
    event.xclient.format = 32;
    real_XSendEvent( display, window, False, NoEventMask, &event );
    real_XFlush( display );
}

static void *bell_thread( void *arg )
{
    static const struct timespec interval = {.tv_nsec = 10000000};
    REAL(XOpenDisplay);
    Display *display = real_XOpenDisplay( bell_display );
    struct bell *entry;
    int waiting;

    while (display)
    {
        nanosleep( &interval, NULL );
        pthread_mutex_lock( &bell_mutex );
        for (waiting = 0, entry = bells; entry; entry = entry->next)
        {
            if (!entry->window) continue;
            if (!entry->rings--)
            {
                entry->window = None;
                continue;
            }
            ring( display, entry->window );
            waiting = 1;
        }
        if (!waiting) pthread_cond_wait( &bell_cond, &bell_mutex );
        pthread_mutex_unlock( &bell_mutex );
    }
    return NULL;
}

/* Starts ringing for this thread, or stops with None. */
static void set_bell( Display *display, Window window )
{
    static int started;

    if (bell ? bell->window == window : !window) return;
    pthread_mutex_lock( &bell_mutex );
    if (!bell && (bell = calloc( 1, sizeof(*bell) )))
    {
        bell->next = bells;
        bells = bell;
    }
    if (bell)
    {
        bell->window = window;
        bell->rings = 300;
    }
    if (window && !started)
    {
        pthread_t thread;
        sigset_t all, old;

        started = 1;
        bell_display = strdup( DisplayString( display ) );
        sigfillset( &all );         /* Wine's signal handlers only work in its own threads */
        pthread_sigmask( SIG_BLOCK, &all, &old );
        if (!pthread_create( &thread, NULL, bell_thread, NULL )) pthread_detach( thread );
        pthread_sigmask( SIG_SETMASK, &old, NULL );
    }
    if (window) pthread_cond_signal( &bell_cond );
    pthread_mutex_unlock( &bell_mutex );
}

static void wake_up( Display *display )
{
    struct context *context = contexts;

    while (context && !context->window) context = context->next;  /* hidden windows have no X window */
    if (!context) return;
    ring( display, context->window );
    set_bell( display, context->window );
}

/* After a call that waited for the input method, and read whatever else had arrived by then. */
static void look_again( Display *display )
{
    collect( display );
    if (ready || QLength( display )) wake_up( display );
}

Bool XFilterEvent( XEvent *event, Window window )
{
    REAL(XFilterEvent);
    Display *display = event->xany.display;
    Bool ret;

    if (!active()) return real_XFilterEvent( event, window );
    if (delivering)  /* it has been through the input method already */
    {
        delivering = 0;
        ret = False;
    }
    else if (event->type != KeyPress && event->type != KeyRelease && event->type != ClientMessage)
    {
        ret = real_XFilterEvent( event, window );
    }
    else
    {
        put_mark( display );
        ret = real_XFilterEvent( event, window );
        collect( display );
    }
    if (!ret) stored = 1;
    return ret;
}

/* Whether the program still has keys to take. Gives up waiting after a second. */
enum { INPUT_STATE = 5 };  /* UserThreadStateInputState */

static int keys_pending(void)
{
    int pending;

    if (!get_input_state && !get_thread_state) return 0;
    asking++;
    pending = get_input_state ? get_input_state() : get_thread_state( INPUT_STATE ) != 0;
    asking--;
    if (!pending) held_since = 0;
    else if (!held_since) held_since = now_ms();
    else if (now_ms() - held_since > 1000) return 0;
    return pending;
}

struct hold
{
    predicate_t predicate;
    XPointer    arg;
    Atom        protocol, more_data;
    int         found;
};

static Bool not_input( Display *display, XEvent *event, XPointer arg )
{
    struct hold *hold = (struct hold *)arg;

    if (event->type == KeyPress || event->type == KeyRelease ||
        (event->type == ClientMessage && event->xclient.message_type &&
         (event->xclient.message_type == hold->protocol || event->xclient.message_type == hold->more_data)))
    {
        hold->found = 1;
        return False;
    }
    return hold->predicate( display, event, hold->arg );
}

/* Hands a committed text to Wine as the event it expects, marked so that the lookup finds it again. */
static void deliver_text( struct item *item )
{
    static __thread int last_id;

    item->event.xkey.x_root = ++last_id;
    item->event.xkey.y_root = MARK;
    item->next = delivered;
    delivered = item;
}

/* Makes Wine pass on the event it stored. It comes here again for the rest. */
static Bool come_back( Display *display )
{
    stored = 0;
    wake_up( display );
    return False;
}

Bool XCheckIfEvent( Display *display, XEvent *event, predicate_t predicate, XPointer arg )
{
    REAL(XCheckIfEvent);
    struct item *item;
    Bool ret;

    if (!active()) return real_XCheckIfEvent( display, event, predicate, arg );
    if (asking) return False;
    set_bell( display, None );

    while ((item = ready) && item->event.xany.display == display && predicate( display, &item->event, arg ))
    {
        if (item->text)
        {
            if (stored) return come_back( display );
            if (!composing)
            {
                ready = item->next;
                type_text( item->text );
                free_item( item );
                continue;
            }
            if (keys_pending()) return come_back( display );
        }
        ready = item->next;
        if (item->text) deliver_text( item );
        *event = item->event;
        if (!item->text) free_item( item );
        delivering = 1;
        return True;
    }
    if (composition_used && !ready)
    {
        static __thread Atom protocol, more_data;
        struct hold hold = { predicate, arg, None, None, 0 };

        if (!protocol)
        {
            REAL(XInternAtom);
            protocol = real_XInternAtom( display, "_XIM_PROTOCOL", False );
            more_data = real_XInternAtom( display, "_XIM_MOREDATA", False );
        }
        hold.protocol = protocol;
        hold.more_data = more_data;
        if (stored || keys_pending())
        {
            if (real_XCheckIfEvent( display, event, not_input, (XPointer)&hold )) return True;
            if (hold.found) return come_back( display );
            stored = 0;
            return False;
        }
    }
    if (!(ret = real_XCheckIfEvent( display, event, predicate, arg ))) stored = 0;
    return ret;
}

int XmbLookupString( XIC ic, XKeyPressedEvent *event, char *buffer, int size, KeySym *keysym, Status *status )
{
    REAL(XmbLookupString);
    struct item **ptr, *item;

    if (event->type == KeyPress && !event->keycode && event->y_root == MARK && active())
    {
        for (ptr = &delivered; (item = *ptr); ptr = &item->next)
        {
            int len;

            if (item->event.xkey.x_root != event->x_root) continue;
            len = strlen( item->text );
            if (keysym) *keysym = NoSymbol;
            if (status) *status = len > size ? XBufferOverflow : XLookupChars;
            if (len > size) return len;
            memcpy( buffer, item->text, len );
            *ptr = item->next;
            free_item( item );
            return len;
        }
    }
    return real_XmbLookupString( ic, event, buffer, size, keysym, status );
}

/* ---------------------------------------------------------------- input contexts */

static xic_proc wine_start, wine_done;

static int composition_start( XIC ic, XPointer client, XPointer call )
{
    TRACE( "composition starts\n" );
    composing = composition_used = 1;
    return wine_start( ic, client, call );
}

static int composition_done( XIC ic, XPointer client, XPointer call )
{
    TRACE( "composition ends\n" );
    composing = 0;
    return wine_done( ic, client, call );
}

#define MAX_ARGS 32
#define ARGS(a) a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9], a[10], a[11], a[12], a[13], a[14], a[15], \
                a[16], a[17], a[18], a[19], a[20], a[21], a[22], a[23], a[24], a[25], a[26], a[27], a[28], a[29], a[30], a[31]

/* Name and value pairs up to a NULL name. */
static void read_args( va_list list, void *args[MAX_ARGS + 1] )
{
    int i;

    memset( args, 0, (MAX_ARGS + 1) * sizeof(*args) );
    for (i = 0; i < MAX_ARGS && (args[i] = va_arg( list, void * )); i += 2) args[i + 1] = va_arg( list, void * );
}

static XIM im_of( XIC ic )
{
    REAL(XIMOfIC);
    return real_XIMOfIC( ic );
}

static Display *display_of( XIM im )
{
    REAL(XDisplayOfIM);
    return real_XDisplayOfIM( im );
}

XVaNestedList XVaCreateNestedList( int unused, ... )
{
    static __thread XICCallback start, done;
    REAL(XVaCreateNestedList);
    void *args[MAX_ARGS + 1];
    va_list list;
    int i;

    va_start( list, unused );
    read_args( list, args );
    va_end( list );

    if (active())
    {
        for (i = 0; i < MAX_ARGS && args[i]; i += 2)
        {
            XICCallback *callback = args[i + 1];

            if (!strcmp( args[i], XNPreeditStartCallback ))
            {
                wine_start = (xic_proc)callback->callback;
                start.client_data = callback->client_data;
                start.callback = (XICProc)composition_start;
                args[i + 1] = &start;
            }
            else if (!strcmp( args[i], XNPreeditDoneCallback ))
            {
                wine_done = (xic_proc)callback->callback;
                done.client_data = callback->client_data;
                done.callback = (XICProc)composition_done;
                args[i + 1] = &done;
            }
        }
    }
    return real_XVaCreateNestedList( unused, ARGS(args), NULL );
}

XIC XCreateIC( XIM im, ... )
{
    REAL(XCreateIC);
    struct context *context;
    void *args[MAX_ARGS + 1];
    Window window = None;
    va_list list;
    XIC ic;
    int i;

    va_start( list, im );
    read_args( list, args );
    va_end( list );
    if (!active()) return real_XCreateIC( im, ARGS(args), NULL );

    put_mark( display_of( im ) );
    ic = real_XCreateIC( im, ARGS(args), NULL );
    look_again( display_of( im ) );
    if (!ic) return NULL;
    for (i = 0; i < MAX_ARGS && args[i]; i += 2)
        if (!strcmp( args[i], XNFocusWindow ) || (!window && !strcmp( args[i], XNClientWindow ))) window = (Window)args[i + 1];
    if ((context = calloc( 1, sizeof(*context) )))
    {
        context->ic = ic;
        context->window = window;
        context->next = contexts;
        contexts = context;
    }
    return ic;
}

/* Wine calls this whenever the caret moves, and libX11 reads everything while it waits for the answer. */
char *XSetICValues( XIC ic, ... )
{
    REAL(XSetICValues);
    void *args[MAX_ARGS + 1];
    Display *display;
    va_list list;
    char *ret;

    va_start( list, ic );
    read_args( list, args );
    va_end( list );
    if (!active()) return real_XSetICValues( ic, ARGS(args), NULL );

    display = display_of( im_of( ic ) );
    put_mark( display );
    ret = real_XSetICValues( ic, ARGS(args), NULL );
    look_again( display );
    return ret;
}

char *XmbResetIC( XIC ic )
{
    REAL(XmbResetIC);
    Display *display;
    char *ret;

    if (!active()) return real_XmbResetIC( ic );
    display = display_of( im_of( ic ) );
    put_mark( display );
    ret = real_XmbResetIC( ic );
    look_again( display );
    return ret;
}

void XDestroyIC( XIC ic )
{
    REAL(XDestroyIC);
    struct context **ptr, *context;

    for (ptr = &contexts; (context = *ptr); ptr = &context->next)
    {
        if (context->ic != ic) continue;
        *ptr = context->next;
        free( context );
        break;
    }
    if (active())
    {
        Display *display = display_of( im_of( ic ) );

        put_mark( display );
        real_XDestroyIC( ic );
        look_again( display );
    }
    else real_XDestroyIC( ic );
}
