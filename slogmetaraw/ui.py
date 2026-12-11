# SPDX-License-Identifier: GPL-3.0-or-later
"""Log MetaRaw window for DaVinci Resolve (Workspace > Scripts > Log MetaRaw).

Layout, top to bottom: buttons, options, live progress, clip list + details,
status bar with the clickable version. The window opens centered on the
DaVinci Resolve window (even in fullscreen), raised above it, and is resizable.

Long operations report live progress: clip parsing runs in a worker thread
(file I/O only — the Resolve API is never called from it), while a UI timer
drains the results and refreshes the window. Writing metadata runs in small
chunks on the timer itself, so every Resolve API call stays on the UI thread.
"""
import datetime
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser

from . import __version__, associate, clipdb, i18n, osx_utils, paths, plugin_cache, resolve_io, update as upd

t = i18n.t

VERSION_STYLE = 'border: none; background: transparent;'
VERSION_STYLE_GREEN = 'color: rgb(46, 204, 113); border: none; background: transparent;'

SOURCES = ('Tutto il Media Pool', 'Clip selezionate nel Media Pool')
COLUMNS = ('Clip', 'Camera', 'Obiettivo', 'Focale', 'Diaframma', 'Shutter', 'ISO / EI',
           'WB', 'Color space', 'Data level', 'Stato', 'id')
EXPORT_DIR = os.path.expanduser('~/Documents/SLogMetaRaw')
TIMER_MS = 100     # UI refresh interval
WATCHDOG_MS = 250  # interval of the window-close watchdog (2 ticks confirm)
# RunLoop keeps the GIL between callbacks: without this pause the worker thread
# advances one step per tick (21 clips took 30 s instead of 0.6 s).
GIL_YIELD = 0.015
WRITE_BUDGET = 0.07        # seconds of SetMetadata calls per timer tick
CLIP_TIMEOUT_FIRST = 10    # seconds for the first clip of a volume: a sleeping disk spins up
CLIP_TIMEOUT_NEXT = 6
CLIP_TIMEOUT_DEEP = 180    # deep acquisition: mecena-clipdb reads the whole clip (clipdb.SCAN_TIMEOUT, plus margin)
UPDATE_TIMEOUT = 8
UI_LOG_PATH = os.path.join(paths.log_dir(), 'ui.log')


def _ui_log(message):
    """Persist failures even when fuscript's console output is unavailable."""
    try:
        os.makedirs(os.path.dirname(UI_LOG_PATH), exist_ok=True)
        with open(UI_LOG_PATH, 'a', encoding='utf-8') as stream:
            stream.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), message))
    except OSError:
        pass


def _log_exception(context):
    detail = traceback.format_exc()
    _ui_log('%s\n%s' % (context, detail))
    try:
        print(detail, file=sys.stderr)
    except Exception:
        pass


def _row_values(name, r):
    m, d = r['meta'], r['display']
    iso = str(m.get('iso') or '')
    if m.get('exposure_index') and m.get('exposure_index') != m.get('iso'):
        iso += ' / EI %s' % m['exposure_index']
    wb = d.get('white_balance_k') or '—'
    if m.get('tint'):
        wb += ' (%s)' % m['tint']
    status = t('letto')
    if r.get('changes'):
        status += t(' · varia: ') + ', '.join(k.replace('_', ' ') for k in r['changes'])
    return [name, resolve_io._short_model(m.get('model')), m.get('lens') or '',
            d.get('focal_length_mm') or '', resolve_io.aperture_text(m), resolve_io.shutter_text(m),
            iso, wb, m.get('color_space') or '',
            m.get('data_level') or m.get('luminance_code_range') or m.get('file_range') or '',
            status]


def _exit_with_resolve():
    """Resolve runs this script in a separate process. If Resolve quits (or crashes)
    while the window is open, that process is left orphaned and can get in the way of
    the next launch, so it follows its parent out. Set the returned event to stop."""
    stop = threading.Event()
    if os.path.splitext(os.path.basename(sys.executable or ''))[0].lower() == 'resolve':
        return stop   # a Workspace script runs inside Resolve: its parent is not Resolve
    parent = os.getppid()
    if os.name == 'nt':   # Windows never reparents: wait on the parent's handle instead
        import ctypes
        kernel32 = ctypes.WinDLL('kernel32')
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        handle = kernel32.OpenProcess(0x00100000, False, parent)   # SYNCHRONIZE
        if not handle:
            return stop

        def gone():
            return kernel32.WaitForSingleObject(handle, 0) == 0   # WAIT_OBJECT_0: the parent exited
    else:
        def gone():
            return os.getppid() != parent   # reparented to launchd/init: Resolve is gone

    def watch():
        while not stop.wait(2):
            if gone():
                os._exit(0)

    threading.Thread(target=watch, daemon=True).start()
    return stop


def _reader_python():
    """Find an actual Python executable, including inside Resolve's host process."""
    executable = sys.executable or ''
    if executable and 'python' in os.path.basename(executable).lower():
        return executable
    # An in-process Workspace script reports Contents/MacOS/Resolve as its
    # executable. Launching that with -m opens another Resolve, not a reader.
    marker = '.app/Contents/'
    if marker in executable:
        contents = executable.split(marker, 1)[0] + marker
        bundled = os.path.join(contents, 'Resources', 'ResolvePython', 'ResolvePython')
        if os.path.isfile(bundled) and os.access(bundled, os.X_OK):
            return bundled
    if os.name == 'nt':   # Resolve.exe hosts the script: same search as the plugin (ChildWin.cpp)
        for python in _windows_pythons():
            if os.path.isfile(python):
                return python
    python = shutil.which('python3')
    if python:
        return python
    raise RuntimeError('Python 3 executable not found for the metadata reader')


def _windows_pythons():
    forced = os.environ.get('SLOGMETARAW_PYTHON')
    if forced:
        yield forced
    yield os.path.join(os.environ.get('ProgramFiles') or r'C:\Program Files',
                       'Blackmagic Design', 'DaVinci Resolve', 'python.exe')
    try:
        import winreg
        found = []
        for root, view in ((winreg.HKEY_CURRENT_USER, 0), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
                           (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY)):
            try:
                core = winreg.OpenKey(root, r'Software\Python\PythonCore', 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with core:
                i = 0
                while True:
                    try:
                        tag = winreg.EnumKey(core, i)
                    except OSError:
                        break
                    i += 1
                    m = re.match(r'3\.(\d+)', tag)
                    if not m or int(m.group(1)) < 6:
                        continue
                    try:
                        with winreg.OpenKey(core, tag + r'\InstallPath') as k:
                            try:
                                exe = winreg.QueryValueEx(k, 'ExecutablePath')[0]
                            except OSError:
                                exe = os.path.join(winreg.QueryValueEx(k, '')[0], 'python.exe')
                    except OSError:
                        continue
                    found.append((int(m.group(1)), exe))
        for _, exe in sorted(found, key=lambda f: -f[0]):
            yield exe
    except ImportError:
        pass
    python = shutil.which('python') or ''
    if python and '\\microsoft\\windowsapps\\' not in python.lower().replace('/', '\\'):
        yield python   # the WindowsApps alias opens the Store instead of running Python


def _reader_env():
    """Resolve's environment without what breaks another Python (same filter as Child.cpp)."""
    env = {k: v for k, v in os.environ.items()
           if k not in ('PYTHONPATH', 'PYTHONHOME', 'LD_PRELOAD')}
    if sys.platform.startswith('linux') and 'LD_LIBRARY_PATH' in env:
        kept = [p for p in env.pop('LD_LIBRARY_PATH').split(':') if p and 'resolve' not in p.lower()]
        if kept:
            env['LD_LIBRARY_PATH'] = ':'.join(kept)
    return env


def _mount_points():
    """Mount points from the kernel table, which does not wait for unresponsive volumes.
    Windows needs none: the drive or share in the path is the volume."""
    if os.name == 'nt':
        return []
    try:
        if sys.platform.startswith('linux'):
            with open('/proc/self/mounts', encoding='utf-8', errors='replace') as f:
                points = [re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), line.split()[1])
                          for line in f if len(line.split()) > 1]
        else:
            out = subprocess.run(['/sbin/mount'], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 universal_newlines=True, timeout=2).stdout
            points = re.findall(r' on (/.*) \([^()]*\)$', out, re.M)   # "/Volumes/Card (1) (exfat, ...)"
    except (OSError, subprocess.SubprocessError):
        return ['/']
    return points or ['/']


def _volume_of(path, mounts):
    """The volume of a clip as its longest mount point (or its drive), without touching the disk."""
    best = os.path.splitdrive(path)[0] or '/'
    for point in mounts:
        if len(point) > len(best) and (path == point or path.startswith(point.rstrip('/') + '/')):
            best = point
    return best


def _spawn_reader(deep=False):
    """One persistent child process that parses clips (--helper mode; deep: --deep).

    Parsing runs in a child so that a clip stuck on a dead volume can be killed:
    the scan must always be able to finish."""
    from .__main__ import _BOOTSTRAP
    lib = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # ResolvePython ignores PYTHONPATH (isolated via ._pth): the library path goes in as data.
    # -X utf8 also makes os.open() accept accented paths when the locale is ASCII (#39)
    return subprocess.Popen([_reader_python(), '-X', 'utf8', '-c', _BOOTSTRAP, lib, '--helper'] + (['--deep'] if deep else []),
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, encoding='utf-8', bufsize=1, env=_reader_env(),
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def _reader_lines(proc):
    """The reader's output lines, collected by a thread: select() takes no pipes on Windows, and a
    thread blocked on half a line never holds up the per-clip deadline. None marks the end."""
    lines = getattr(proc, '_slog_lines', None)
    if lines is None:
        lines = proc._slog_lines = queue.Queue()

        def pump():
            try:
                for line in proc.stdout:
                    lines.put(line)
            except (OSError, ValueError):   # pipe closed by _stop_reader
                pass
            lines.put(None)

        threading.Thread(target=pump, daemon=True).start()
    return lines


def _read_result(proc, deadline, cancelled=None):
    """One JSON result line from the reader, or None on timeout/death."""
    lines = _reader_lines(proc)
    while True:
        if cancelled is not None and cancelled.is_set():
            return None
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        try:
            line = lines.get(timeout=min(remaining, 0.5))
        except queue.Empty:
            continue
        if line is None:
            lines.put(None)   # child died: it stays dead for later calls
            return None
        try:
            return json.loads(line)
        except ValueError:
            continue     # stray non-JSON line: keep waiting


def _stop_reader(proc):
    """Reap helper processes and close their pipes, including after a timeout.

    A child stuck in uninterruptible I/O (dead network volume) survives kill(): its stdout stays open,
    because close() would wait for the pump thread's blocked read and freeze the scan.
    """
    if proc is None:
        return
    try:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        pass
    pipes = (proc.stdin, proc.stdout) if proc.poll() is not None else (proc.stdin,)
    for pipe in pipes:
        if pipe is not None:
            try:
                pipe.close()
            except OSError:
                pass


def main(resolve, fusion, bmd, selftest=False):
    watcher = _exit_with_resolve()
    ui = fusion.UIManager
    disp = bmd.UIDispatcher(ui)
    def current_project():
        return resolve.GetProjectManager().GetCurrentProject()

    state = {
        'project': None,    # name of the project the results were read from
        'clips': {},        # uid -> MediaPoolItem (used only while writing, on the UI thread)
        'results': {},      # uid -> result of the read
        'pair_src': [],     # [(uid, name)] camera clips chosen by hand, in recording order
        'pair_dst': [],     # [(uid, clip, name)] clips chosen by hand that receive the values
        'pairs': [],        # associations shown in the table (associate.associate() or by hand)
        'running': None,    # None | 'read' | 'write'
        'done': [],         # rows produced by the reader thread, drained by the timer
        'total': 0,
        'processed': 0,
        'finished': False,
        'summary': '',
        'had_errors': False,
        'write_queue': [],  # [(uid, clip, result)] still to be written
        'write_failed': 0,
        'write_broken': 0,
        'write_cs': [],
        'updating': False,      # update check in progress
        'update_done': None,    # result of the worker thread, applied by the timer
        'update_serial': 0,
        'update_started': 0.0,
        'update_newer': False,  # a newer release is available: the chip is green
        'update_url': '',
        'update_latest': '',
        # Details sections the user opened or closed, by section title: they stay as left when
        # another clip is selected or the clips are read again (atlas: beh:ui.details.sections)
        'detail_open': {},
        'detail_items': [],     # [(title, top-level item)] of the clip shown now
    }
    done_idx = [0]  # number of 'done' entries already shown
    reader_cancelled = threading.Event()
    reader_thread = None
    update_thread = [None]
    closing = [False]
    watchdog_gone = [0]  # consecutive watchdog ticks with the native window gone

    # geometry: centered on the Resolve window, clamped to the main display
    b = osx_utils.resolve_window_bounds() or osx_utils.display_bounds() or (0, 0, 1920, 1080)
    db = osx_utils.display_bounds() or b
    w = max(680, min(1000, int(b[2] * 0.72)))
    h = max(400, min(620, int(b[3] * 0.68)))
    x = max(db[0], min(b[0] + (b[2] - w) // 2, db[0] + db[2] - w))
    y = max(db[1], min(b[1] + (b[3] - h) // 2, db[1] + db[3] - h))

    win = disp.AddWindow({
        'ID': 'SLogMetaRawWin',
        'WindowTitle': t('Log MetaRaw %s – metadata camera nel Media Pool · Ivan Mazzone + Claude (@Ivan_94m)') % __version__,
        'Geometry': [x, y, w, h],
        # No 'Events': {'Close': True}: on Resolve 21.1 (macOS) it swallows the
        # title-bar close without forwarding it, and the window cannot be closed.
    }, ui.VGroup({'Spacing': 4}, [
        # the version doubles as the update action: green and clickable when newer
        ui.HGroup({'Weight': 0}, [
            ui.Label({'Text': 'Log MetaRaw', 'Weight': 1}),
            ui.Label({'ID': 'UpdateIcon', 'Weight': 0, 'Text': ''}),
            ui.Button({'ID': 'Version', 'Text': 'v' + __version__, 'Weight': 0,
                       'StyleSheet': VERSION_STYLE,
                       'ToolTip': t('Controllo aggiornamenti: in arrivo')}),
        ]),
        ui.HGroup({'Weight': 0}, [
            ui.ComboBox({'ID': 'Source', 'Weight': 1, 'MaximumSize': [240, 100],
                         'ToolTip': t('Quali clip leggere')}),
            ui.Button({'ID': 'Read', 'Text': t('1 · Leggi metadata'), 'Weight': 0}),
            ui.Button({'ID': 'Write', 'Text': t('2 · Scrivi in Resolve'), 'Weight': 0}),
            ui.Button({'ID': 'Export', 'Text': t('Esporta CSV'), 'Weight': 0,
                       'ToolTip': t('CSV con i campi custom, da importare in Resolve')}),
            # Do not call this widget Close: that name is reserved by the
            # window-level event namespace in Resolve's UIDispatcher.
            ui.Button({'ID': 'CloseButton', 'Text': t('Chiudi'), 'Weight': 0,
                       'ToolTip': t('Chiude la finestra Log MetaRaw')}),
        ]),
        ui.HGroup({'Weight': 0}, [
            ui.CheckBox({'ID': 'Tags', 'Weight': 0, 'Text': t('Tag per camera'),
                         'ToolTip': t('Aggiunge camera, gamma e primarie alle keyword di ogni clip (smart bin)')}),
            ui.CheckBox({'ID': 'Overwrite', 'Weight': 0, 'Checked': True, 'Text': t('Sovrascrivi metadata'),
                         'ToolTip': t('Se spento, riempie solo i campi vuoti e lascia i valori già presenti')}),
            ui.CheckBox({'ID': 'SetICS', 'Weight': 0, 'Text': t('Imposta anche Input Color Space'),
                         'ToolTip': t('RCM dai metadata. Attenzione: dopo non si può riportare a "Project" da script')}),
            ui.CheckBox({'ID': 'SetLevels', 'Weight': 0, 'Checked': True, 'Text': t('Correggi il Data Level'),
                         'ToolTip': t('Imposta Data Level = Full o Video in Attributi clip secondo la gamma di '
                                      'ripresa: è la correzione vera, vale per tutto il progetto')}),
            ui.CheckBox({'ID': 'Deep', 'Weight': 0, 'Text': t('Acquisizione profonda (IMU)'),
                         'ToolTip': t('Con Mecena Motion installato: giroscopio, accelerometro e obiettivo di ogni '
                                      'fotogramma nel MecenaClipDB, letto da Stabilize. Più lenta.')}),
        ]),
        ui.HGroup({'Weight': 0}, [
            ui.Label({'ID': 'Progress', 'Weight': 1, 'Text': ''}),
            ui.Label({'ID': 'Percent', 'Weight': 0, 'Text': '',
                      'Alignment': {'AlignRight': True}}),
        ]),
        ui.HGroup({'Weight': 1}, [
            ui.Tree({'ID': 'Clips', 'Weight': 3, 'SortingEnabled': True,
                     'Events': {'CurrentItemChanged': True, 'ItemClicked': True}}),
            ui.Tree({'ID': 'Details', 'Weight': 2}),
        ]),
        # clips without camera data of their own (ProRes RAW, external recorders): find their camera clip, copy
        ui.HGroup({'Weight': 0}, [
            ui.Button({'ID': 'PairFind', 'Text': t('Trova associazioni'), 'Weight': 0,
                       'ToolTip': t('Fra le clip lette: per ogni ProRes RAW o clip di registratore cerca la clip '
                                    'della camera registrata insieme (timecode, poi orari dei file, poi ordine '
                                    'nella giornata)')}),
            ui.Button({'ID': 'PairSources', 'Text': t('Originali = selezione'), 'Weight': 0,
                       'ToolTip': t('A mano: le clip camera selezionate nel Media Pool, già lette con "Leggi metadata"')}),
            ui.Button({'ID': 'PairTargets', 'Text': t('Registratore = selezione'), 'Weight': 0,
                       'ToolTip': t('A mano: le clip da riempire (ProRes RAW, ProRes), selezionate nel Media Pool')}),
            ui.CheckBox({'ID': 'PairEnable', 'Weight': 0, 'Text': t('Copia su clip senza metadata'),
                         'ToolTip': t('Scrive sulle clip senza dati obiettivo, diaframma, fuoco, ISO/EI, shutter '
                                      'della clip camera associata. Solo su richiesta.')}),
            ui.CheckBox({'ID': 'PairGyro', 'Weight': 0, 'Text': t('Collega giroscopio'),
                         'ToolTip': t('Stabilize usa i dati di movimento della clip camera (MecenaClipDB)')}),
            ui.CheckBox({'ID': 'PairUnsure', 'Weight': 0, 'Text': t('Anche incerte'),
                         'ToolTip': t('Scrive anche le associazioni ad affidabilità bassa')}),
            ui.Button({'ID': 'PairCopy', 'Text': t('Copia sulle clip'), 'Weight': 0}),
            ui.Label({'ID': 'PairInfo', 'Weight': 1, 'Text': ''}),
        ]),
        ui.Tree({'ID': 'Pairs', 'Weight': 0, 'MinimumSize': [100, 90], 'MaximumSize': [4000, 110]}),
        ui.HGroup({'Weight': 0}, [
            ui.Label({'ID': 'Status', 'Weight': 1, 'Text': ''}),
        ]),
    ]))
    _ui_log('UI START source=%s pid=%s' % (__file__, os.getpid()))

    itm = win.GetItems()
    for s in SOURCES:
        itm['Source'].AddItem(t(s))
    itm['Source'].CurrentIndex = 0
    clips_tree = itm['Clips']
    clips_tree.ColumnCount = len(COLUMNS)
    clips_tree.SetHeaderLabels([t(c) for c in COLUMNS])
    for i, cw in enumerate((160, 60, 180, 55, 60, 60, 90, 70, 140, 100, 140, 0)):
        clips_tree.ColumnWidth[i] = cw
    details = itm['Details']
    details.ColumnCount = 2
    details.SetHeaderLabels([t('Campo (come Catalyst)'), t('Valore')])
    details.ColumnWidth[0] = 230
    pairs_tree = itm['Pairs']
    pairs_tree.ColumnCount = 4
    pairs_tree.SetHeaderLabels([t('Clip camera'), t('Clip senza dati'), t('Associazione'), t('Stato')])
    for i, cw in enumerate((220, 220, 330, 200)):
        pairs_tree.ColumnWidth[i] = cw

    timer = None

    def status(text):
        itm['Status'].Text = text

    def set_progress(text, pct):
        itm['Progress'].Text = text
        itm['Percent'].Text = ('%d%%' % pct) if pct is not None else ''

    def set_running(mode):
        state['running'] = mode
        for key in ('Source', 'Read', 'Write', 'Export', 'PairFind', 'PairSources', 'PairTargets', 'PairCopy'):
            itm[key].Enabled = mode is None
        itm['Version'].Enabled = mode is None and not state['updating']

    def _stop_timer(which=None):
        try:
            (which if which is not None else timer).Stop()
        except Exception:
            pass

    def _stop_update_timer():
        if update_timer is not None:
            _stop_timer(update_timer)

    def _hide_window(context):
        """Hide a Resolve window even when its native proxy is half-invalid."""
        try:
            hide = getattr(win, 'Hide', None)
            if callable(hide):
                hide()
        except Exception:
            _log_exception(context)
        # Resolve 21.x can leave the proxy visible after Hide() while the
        # dispatcher is unwinding. Setting the property is harmless when the
        # proxy is healthy and fixes that stale native wrapper case.
        try:
            win.Visible = False
        except Exception:
            pass

    def close_window(ev=None, native_gone=False):
        """Hide the window, then leave the dispatcher loop (idempotent).

        Hiding first keeps a stale native window off screen while the reader
        thread is stopped; native_gone=True comes from the watchdog.
        """
        if closing[0]:
            return
        _ui_log('Close event received%s' % (' (native window already gone)' if native_gone else ''))
        closing[0] = True
        reader_cancelled.set()
        state['running'] = None
        state['updating'] = False
        _stop_timer()
        _stop_update_timer()
        if not native_gone:
            _hide_window('Window hide on close')
        try:
            disp.ExitLoop()
        except Exception:
            _log_exception('Dispatcher exit on close')

    def _window_visible():
        """True/False from the window proxy, None when it cannot be read.

        None never counts as closed: a transient dispatcher hiccup must not
        close a healthy window."""
        try:
            return bool(win.Visible)
        except Exception:
            return None

    def _watchdog_tick():
        """Catch a native close that Resolve 21.x never forwarded as an event.

        Two consecutive ticks with the window gone confirm it (one stray read is ignored)."""
        try:
            if closing[0]:
                return
            if _window_visible() is False:
                watchdog_gone[0] += 1
            else:
                watchdog_gone[0] = 0
            if watchdog_gone[0] >= 2:
                _ui_log('Native window closed without a Close event (watchdog)')
                close_window(native_gone=True)
        except Exception:
            pass

    def guard(fn):
        """An exception inside a callback closes the script window: report it instead."""
        def wrapper(ev=None):
            try:
                return fn(ev)
            except Exception as exc:
                detail = traceback.format_exc()
                _ui_log('Callback: %s\n%s' % (fn.__name__, detail))
                status(t('Errore: %s  (dettagli nella console di Resolve)') % exc)
                try:
                    print(detail, file=sys.stderr)
                except Exception:
                    pass
        return wrapper

    # --- reading ------------------------------------------------------------

    def gather():
        project = current_project()     # the user may switch project while the window is open
        if project is None:
            return []
        state['project'] = project.GetName()
        mp = project.GetMediaPool()
        src = itm['Source'].CurrentIndex
        if src == 0:
            clips = list(resolve_io.iter_media_pool_clips(mp.GetRootFolder()))
        else:
            clips = mp.GetSelectedClips() or []
        out = []
        for c in clips:
            path = resolve_io.clip_path(c)
            if path and '\n' not in path and '\r' not in path:    # the reader takes one path per line
                out.append({'uid': c.GetUniqueId(), 'clip': c, 'name': c.GetName(), 'path': path})
        return out

    def read_worker(entries, deep=False):
        ok = skipped = errors = slow = 0
        cache_error = None
        proc = None
        started = time.monotonic()
        mounts = _mount_points()
        seen = set()      # volumes with a clip already read: the next ones get the shorter limit
        dead = {}         # volume -> clips not read after it stopped answering
        try:
            for entry in entries:
                if reader_cancelled.is_set():
                    break
                uid, name, path = entry['uid'], entry['name'], entry['path']
                row = {'uid': uid}
                volume = _volume_of(path, mounts)
                if volume in dead:
                    dead[volume] += 1
                    row['values'] = [name] + [''] * 9 + [t('saltata: il volume non risponde')]
                    state['done'].append(row)
                    state['processed'] += 1
                    continue
                limit = (CLIP_TIMEOUT_DEEP if deep else
                         CLIP_TIMEOUT_NEXT if volume in seen else CLIP_TIMEOUT_FIRST)
                seen.add(volume)
                msg = None
                if proc is None:
                    proc = _spawn_reader(deep)
                try:
                    proc.stdin.write(path + '\n')
                    proc.stdin.flush()
                    msg = _read_result(proc, time.monotonic() + limit, reader_cancelled)
                except (OSError, UnicodeError):
                    msg = None
                if msg is None:
                    code = proc.poll()
                    _stop_reader(proc)
                    proc = None
                    if reader_cancelled.is_set():
                        break
                    if code is not None:   # the reader died on this clip: the volume is not slow
                        row['values'] = [name] + [''] * 9 + [t('errore: %s') % ('reader exit %d' % code)]
                        errors += 1
                    else:
                        row['values'] = [name] + [''] * 9 + [t('saltata: lettura troppo lenta (>%ds)') % limit]
                        dead[volume] = 1
                        slow += 1
                elif msg.get('ok'):
                    r = msg['result']
                    try:
                        row['values'] = _row_values(name, r)
                    except Exception as exc:   # values this code does not expect: this clip only, not the scan
                        _log_exception('Clip %s' % name)
                        row['values'] = [name] + [''] * 9 + [t('errore: %s') % exc]
                        errors += 1
                    else:
                        try:
                            plugin_cache.write_cache(r)
                        except OSError as exc:   # disk full or unwritable folder
                            cache_error = str(exc)
                        except Exception as exc:
                            _log_exception('Plugin record %s' % name)
                            cache_error = str(exc)
                        state['results'][uid] = r
                        ok += 1
                elif msg.get('kind') == 'dataless':
                    row['values'] = [name] + [''] * 9 + [t('saltata: file non presente in locale')]
                    skipped += 1
                else:
                    row['values'] = [name] + [''] * 9 + [t('errore: %s') % msg.get('error', 'sconosciuto')]
                    errors += 1
                state['done'].append(row)
                state['processed'] += 1
            msg_text = (t('Lette %d clip · saltate %d · lente %d · errori %d. Seleziona una riga per vedere tutti i dati, poi "Scrivi in Resolve".')
                        % (ok, skipped, slow, errors))
            for volume, count in dead.items():
                msg_text += ' ' + t('Il volume «%s» non risponde: saltate %d clip.') % (
                    os.path.basename(volume) or volume, count)
            if cache_error:
                msg_text += t('  ATTENZIONE: scheda per il plugin non salvata (%s).') % cache_error
            state['summary'] = msg_text
            state['had_errors'] = bool(errors or slow or cache_error)
            _ui_log('Lettura: %d clip in %.2f s' % (state['processed'], time.monotonic() - started))
        except Exception as exc:
            _log_exception('Metadata reader')
            state['summary'] = t('Errore: %s  (dettagli nella console di Resolve)') % exc
            state['had_errors'] = True
        finally:
            _stop_reader(proc)
            state['finished'] = True

    def _drain_read():
        finished = state['finished']   # read first: a row added after the loop is drained next tick
        d = state['done']
        while done_idx[0] < len(d):
            row = d[done_idx[0]]
            done_idx[0] += 1
            item = clips_tree.NewItem()
            for i, v in enumerate(row['values'] + [row['uid']]):
                item.Text[i] = str(v)
            clips_tree.AddTopLevelItem(item)
        total = state['total']
        n = state['processed']
        set_progress(t('Lettura metadata… %d/%d') % (n, total), int(n * 100 / total) if total else 100)
        if finished:
            _finalize_read()

    def _finalize_read():
        _stop_timer()
        set_running(None)
        set_progress('', None)
        status(state['summary'])
        osx_utils.play_sound(not state['had_errors'])

    def on_read(ev, sync=False):
        nonlocal reader_thread
        clips_tree.Clear()
        _remember_detail_sections()
        details.Clear()
        state['clips'].clear()
        state['results'].clear()
        state['done'] = []
        done_idx[0] = 0
        state['processed'] = 0
        state['finished'] = False
        state['had_errors'] = False
        gathered = gather()
        if not gathered:
            status(t('Nessuna clip MP4/MXF trovata per l\'origine scelta.'))
            set_progress('', None)
            return
        state['clips'] = {g['uid']: g['clip'] for g in gathered}
        state['total'] = len(gathered)
        set_running('read')
        set_progress(t('Lettura metadata… %d/%d') % (0, len(gathered)), 0)
        deep = bool(itm['Deep'].Checked)   # widgets are read here, on the UI thread
        if sync or not TIMER_OK:
            read_worker(gathered, deep)
            _drain_read()
        else:
            timer.Start()
            reader_thread = threading.Thread(target=read_worker, args=(gathered, deep), daemon=True)
            reader_thread.start()

    # --- writing -------------------------------------------------------------

    def on_write(ev):
        if not state['results']:
            status(t('Prima premi "Leggi metadata".'))
            return
        project = current_project()
        if project is None or project.GetName() != state['project']:
            status(t('Il progetto è cambiato: premi di nuovo "Leggi metadata".'))
            return
        state['write_queue'] = [(uid, state['clips'][uid], r)
                                for uid, r in state['results'].items() if uid in state['clips']]
        if not state['write_queue']:
            status(t('Nessuna clip letta da scrivere.'))
            return
        state['total'] = len(state['write_queue'])
        state['processed'] = 0
        state['write_failed'] = state['write_broken'] = 0
        state['write_cs'] = []
        state['write_levels'] = []
        state['finished'] = False
        # every property read is a call into Resolve: once per write, not once per clip
        state['write_opts'] = {'set_color_space': itm['SetICS'].Checked, 'overwrite': itm['Overwrite'].Checked,
                               'add_tags': itm['Tags'].Checked, 'set_data_level': itm['SetLevels'].Checked}
        set_running('write')
        set_progress(t('Scrittura in Resolve… %d/%d') % (0, state['total']), 0)
        if TIMER_OK:
            timer.Start()
        else:
            while not state['finished']:
                _pump_write()

    def _pump_write():
        stop = time.monotonic() + WRITE_BUDGET
        while True:
            if not state['write_queue']:
                state['finished'] = True
                break
            if time.monotonic() >= stop:
                break
            uid, clip, r = state['write_queue'].pop(0)
            try:
                rep = resolve_io.apply_to_clip(clip, r, **state['write_opts'])
            except Exception:   # one problematic clip must not stop the others
                _log_exception('Metadata write')
                state['write_broken'] += 1
            else:
                state['write_failed'] += len(rep['failed'])
                if rep['color_space']:
                    state['write_cs'].append(rep['color_space'])
                if (rep.get('data_level') or {}).get('set'):
                    state['write_levels'].append(rep['data_level']['set'])
            state['processed'] += 1
        total = state['total']
        n = state['processed']
        set_progress(t('Scrittura in Resolve… %d/%d') % (n, total), int(n * 100 / total) if total else 100)
        if state['finished']:
            _finalize_write()

    def _finalize_write():
        _stop_timer()
        set_running(None)
        set_progress('', None)
        written = state['processed'] - state['write_broken']
        msg = t('Metadata scritti su %d clip.') % written
        if state['write_failed']:
            msg += t(' %d campi rifiutati da Resolve (vedi console).') % state['write_failed']
        if state['write_cs']:
            msg += t(' Input Color Space impostato su %d clip.') % len(state['write_cs'])
        if state['write_levels']:
            msg += t(' Data Level corretto su %d clip.') % len(state['write_levels'])
        if state['write_broken']:
            msg += t(' %d clip non scritte (vedi console).') % state['write_broken']
        status(msg)
        osx_utils.play_sound(state['write_broken'] == 0 and state['write_failed'] == 0)

    # --- copy onto clips without metadata ---------------------------------------------

    def _selected():
        project = current_project()
        if project is None:
            return []
        clips = project.GetMediaPool().GetSelectedClips() or []
        return sorted(clips, key=lambda c: resolve_io.natural_key(c.GetName()))

    def _pair_text(p):
        if p['method'] == 'manuale':
            return t('a mano, in ordine di nome')
        return '%s · %s · %+g frame · %s' % (t(p['method']), t(p['confidence']), p['offset'], p['note'])

    def _show_pairs(states=None):
        pairs_tree.Clear()
        for i, p in enumerate(state['pairs']):
            item = pairs_tree.NewItem()
            item.Text[0], item.Text[1] = p['source_name'], p['target_name']
            item.Text[2] = _pair_text(p)
            item.Text[3] = (states or {}).get(i, '')
            pairs_tree.AddTopLevelItem(item)

    def _manual_pairs():
        pairs, leftover = resolve_io.pair_clips(state['pair_src'], state['pair_dst'])
        state['pairs'] = [{'source': uid, 'source_name': sname, 'target': tuid, 'target_clip': clip,
                           'target_name': dname, 'method': 'manuale', 'offset': 0.0, 'confidence': 'manuale',
                           'note': ''} for (uid, sname), (tuid, clip, dname) in pairs]
        info = t('%d coppie') % len(pairs)
        if leftover:
            info += t(' · %d clip senza partner (numero diverso)') % leftover
        itm['PairInfo'].Text = info if (state['pair_src'] or state['pair_dst']) else ''
        _show_pairs()

    def on_pair_find(ev):
        if not state['results']:
            status(t('Premi prima "Leggi metadata" sulle clip camera e su quelle senza dati.'))
            return
        items = []
        for uid, r in state['results'].items():
            clip = state['clips'].get(uid)
            props = {}
            if clip is not None:
                for key in ('Start TC', 'FPS', 'Frames', 'Date Created'):
                    try:
                        props[key] = clip.GetClipProperty(key)
                    except Exception:
                        pass
            items.append(associate.facts(uid, r, props))
        pairs, left = associate.associate(items)
        state['pairs'] = pairs
        state['pair_src'], state['pair_dst'] = [], []
        _show_pairs()
        counts = {c: sum(1 for p in pairs if p['confidence'] == c) for c in associate.CONFIDENCE}
        itm['PairInfo'].Text = t('%d associazioni (alta %d, media %d, bassa %d) · %d senza') % (
            len(pairs), counts['alta'], counts['media'], counts['bassa'], len(left))
        status(t('Controlla le associazioni, poi spunta "Copia su clip senza metadata" e premi "Copia sulle clip".')
               if pairs else t('Nessuna associazione: leggi anche le clip della camera, o scegli le coppie a mano.'))

    def on_pair_sources(ev):
        state['pair_src'] = [(c.GetUniqueId(), c.GetName()) for c in _selected()]
        _manual_pairs()
        status(t('Originali: %d clip, in ordine di nome. La prima è l\'ancora, le altre seguono in sequenza.')
               % len(state['pair_src']))

    def on_pair_targets(ev):
        state['pair_dst'] = [(c.GetUniqueId(), c, c.GetName()) for c in _selected()]
        _manual_pairs()
        status(t('Registratore: %d clip, in ordine di nome. La prima è l\'ancora, le altre seguono in sequenza.')
               % len(state['pair_dst']))

    def on_pair_copy(ev):
        if not itm['PairEnable'].Checked:
            status(t('Spunta "Copia su clip senza metadata" per abilitare la copia.'))
            return
        project = current_project()
        if project is None or project.GetName() != state['project']:
            status(t('Il progetto è cambiato: premi di nuovo "Leggi metadata".'))
            return
        pairs = state['pairs']
        if not pairs:
            status(t('Scegli prima gli originali e le clip del registratore.'))
            return
        done, states = 0, {}
        for i, p in enumerate(pairs):
            r = state['results'].get(p['source'])
            target = p.get('target_clip') or state['clips'].get(p['target'])
            path = resolve_io.any_clip_path(target) if target is not None else ''
            if r is None:
                states[i] = t('originale non letto')
            elif p['confidence'] == 'bassa' and not itm['PairUnsure'].Checked:
                states[i] = t('saltata: incerta')
            elif p['method'] == 'manuale' and path.lower().endswith(resolve_io.SONY_EXTS):
                states[i] = t('saltata: è una clip Sony')
            elif not path:
                states[i] = t('saltata: file non trovato')
            else:
                try:
                    resolve_io.apply_copy(target, r, p['source_name'], overwrite=itm['Overwrite'].Checked,
                                          add_tags=itm['Tags'].Checked, association=p)
                    states[i] = t('copiata')
                    done += 1
                except Exception:
                    _log_exception('Metadata copy')
                    states[i] = t('errore (vedi console)')
                    continue
                if itm['PairGyro'].Checked:
                    ok, detail = clipdb.link(path, r['path'], p['offset'])
                    states[i] += ' · ' + (t('giroscopio collegato') if ok else t('giroscopio: %s') % detail)
        _show_pairs(states)
        status(t('Metadata copiati su %d clip su %d.') % (done, len(pairs)))
        osx_utils.play_sound(done == len(pairs))

    # --- details / export -----------------------------------------------------

    def _remember_detail_sections():
        for title, item in state['detail_items']:
            try:
                state['detail_open'][title] = bool(item.Expanded)
            except Exception:   # the item may already be gone: keep what was known
                pass
        state['detail_items'] = []

    def _section_open(title, default):
        return state['detail_open'].get(title, default)

    def show_details(uid):
        _remember_detail_sections()
        details.Clear()
        r = state['results'].get(uid)
        if not r:
            return
        for title, rows in r['sections']:
            if not rows:
                continue
            parent = details.NewItem()
            parent.Text[0] = t(title)
            parent.Text[1] = t('%d campi') % len(rows)
            details.AddTopLevelItem(parent)
            for label, val in rows:
                child = details.NewItem()
                child.Text[0] = str(t(label))
                child.Text[1] = str(val)
                parent.AddChild(child)
            parent.Expanded = _section_open(title, not title.startswith(('TAG NON', 'STABILIZZ')))
            state['detail_items'].append((title, parent))
        if r.get('warnings'):
            parent = details.NewItem()
            parent.Text[0] = t('AVVISI')
            details.AddTopLevelItem(parent)
            for w in i18n.warning_texts(r):
                child = details.NewItem()
                child.Text[0] = w
                parent.AddChild(child)
            parent.Expanded = _section_open('AVVISI', True)
            state['detail_items'].append(('AVVISI', parent))

    def on_select(ev):
        item = ev.get('item') if isinstance(ev, dict) else None
        if item is None:
            item = clips_tree.CurrentItem()
        if item is not None:
            show_details(item.Text[len(COLUMNS) - 1])

    def on_export(ev):
        if not state['results']:
            status(t('Prima premi "Leggi metadata".'))
            return
        os.makedirs(EXPORT_DIR, exist_ok=True)
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        name = '%s_%s.csv' % (re.sub(r'[\\/:*?"<>|]', '-', state['project'] or 'SLogMetaRaw'), stamp)
        path = resolve_io.export_csv(list(state['results'].values()), os.path.join(EXPORT_DIR, name))
        status(t('CSV salvato: %s  →  in Resolve: File › Import › Metadata, con "crea campi custom" attivo.') % path)

    # --- timer ------------------------------------------------------------------

    def on_timer(ev=None):
        who = ev.get('who') if isinstance(ev, dict) else None
        if who == 'WatchdogTimer':
            _watchdog_tick()
            return
        if who in ('UpdateTimer', None):
            _update_tick()
            if who:
                return
        if state['running'] == 'read':
            if reader_thread is not None:
                reader_thread.join(GIL_YIELD)
            _drain_read()
        elif state['running'] == 'write':
            _pump_write()

    TIMER_OK = False
    update_timer = None
    try:
        timer = ui.Timer({'ID': 'ProgressTimer', 'Interval': TIMER_MS})
        update_timer = ui.Timer({'ID': 'UpdateTimer', 'Interval': TIMER_MS})
        if timer is None or update_timer is None:
            raise RuntimeError('UIManager Timer unavailable')
        # Timeout events of a standalone UITimer reach the dispatcher only: a
        # handler registered as win.On.ProgressTimer is accepted but never called.
        disp.On.Timeout = guard(on_timer)
        TIMER_OK = True
    except Exception:
        timer = update_timer = None

    # Always-on slow timer: catches a native close that Resolve never reported
    # as an event. Without it the "Chiudi" button still closes the window.
    WATCHDOG_OK = False
    watchdog = None
    try:
        watchdog = ui.Timer({'ID': 'WatchdogTimer', 'Interval': WATCHDOG_MS})
        if watchdog is None:
            raise RuntimeError('UIManager Timer unavailable')
        WATCHDOG_OK = True
    except Exception:
        watchdog = None

    # --- events ------------------------------------------------------------------

    win.On.Read.Clicked = guard(on_read)
    win.On.Write.Clicked = guard(on_write)
    win.On.Export.Clicked = guard(on_export)
    win.On.PairFind.Clicked = guard(on_pair_find)
    win.On.PairSources.Clicked = guard(on_pair_sources)
    win.On.PairTargets.Clicked = guard(on_pair_targets)
    win.On.PairCopy.Clicked = guard(on_pair_copy)
    win.On.Clips.CurrentItemChanged = guard(on_select)
    win.On.Clips.ItemClicked = guard(on_select)
    # the title bar reaches close_window by event or through the watchdog; the
    # "Chiudi" button always works
    win.On.CloseButton.Clicked = close_window
    win.On.SLogMetaRawWin.Close = close_window

    # --- update check -----------------------------------------------------------

    def _update_worker(serial):
        try:
            result = upd.check()
        except Exception as exc:
            _log_exception('Update check')
            result = upd.blank()
            result['error'] = str(exc)
        state['update_done'] = (serial, result)   # the tick drops an answer from an older check

    def _update_tick():
        if not state['updating']:
            return
        if update_thread[0] is not None:
            update_thread[0].join(GIL_YIELD)
        done = state['update_done']
        if done is not None and done[0] != state['update_serial']:
            state['update_done'] = done = None
        if done is not None:
            _apply_update()
        elif time.monotonic() - state['update_started'] > UPDATE_TIMEOUT:
            state['updating'] = False
            state['update_serial'] += 1
            _stop_update_timer()
            set_running(state['running'])
            itm['UpdateIcon'].Text = ''
            itm['Version'].ToolTip = t('Aggiornamenti non verificati')
            status(t('Aggiornamenti non verificati: GitHub non ha risposto entro %d s.') % UPDATE_TIMEOUT)

    def _apply_update():
        state['updating'] = False
        set_running(state['running'])
        res = state['update_done'][1] if state['update_done'] else upd.blank()
        itm['UpdateIcon'].Text = ''
        if res.get('newer') and res.get('dmg_url'):
            state['update_newer'] = True
            state['update_url'] = res['dmg_url']
            state['update_latest'] = res['latest']
            itm['Version'].StyleSheet = VERSION_STYLE_GREEN
            itm['Version'].ToolTip = t('Disponibile la %s: clicca per scaricare') % res['latest']
            status(t('Disponibile la %s: clicca per scaricare') % res['latest'])
        elif res.get('error'):
            state['update_newer'] = False
            state['update_url'] = ''
            itm['Version'].StyleSheet = VERSION_STYLE
            itm['Version'].ToolTip = t('Controllo aggiornamenti: in arrivo')
            status(t('Controllo non riuscito: %s') % res['error'])
        else:
            state['update_newer'] = False
            state['update_url'] = ''
            itm['Version'].StyleSheet = VERSION_STYLE
            itm['Version'].ToolTip = t('Nessuna versione più recente (sei alla %s).') % res['current']
            status(t('Nessuna versione più recente (sei alla %s).') % res['current'])
        _stop_update_timer()

    def on_version(ev):
        if state['running'] or state['updating']:
            return
        if state['update_newer'] and state['update_url']:
            # the program only starts the download, nothing else
            try:
                webbrowser.open(state['update_url'])
                status(t('Download di Log MetaRaw %s avviato.') % state['update_latest'])
            except Exception:
                status(t('Controllo non riuscito: %s') % 'browser')
            return
        state['updating'] = True
        set_running(None)
        state['update_done'] = None
        state['update_serial'] += 1
        state['update_started'] = time.monotonic()
        itm['UpdateIcon'].Text = '🔍'
        itm['Version'].ToolTip = t('Controllo aggiornamenti…')
        if TIMER_OK:
            update_thread[0] = threading.Thread(target=_update_worker, args=(state['update_serial'],), daemon=True)
            update_thread[0].start()
            update_timer.Start()
        else:
            _update_worker(state['update_serial'])
            _apply_update()

    win.On.Version.Clicked = guard(on_version)

    status(t('Scegli le clip e premi "Leggi metadata". I file originali non vengono mai modificati.'))

    win.Show()
    try:
        win.Raise()   # stay in front of DaVinci Resolve, windowed or fullscreen
    except Exception:
        pass

    if selftest:  # used by automated checks: read everything, show the first clip, close
        itm['Source'].CurrentIndex = 0
        on_read(None, sync=True)
        first = clips_tree.TopLevelItem(0)
        if first is not None:
            show_details(first.Text[len(COLUMNS) - 1])
        info = {'status': itm['Status'].Text, 'rows': clips_tree.TopLevelItemCount(),
                'details': details.TopLevelItemCount()}
        win.Hide()
        watcher.set()
        return info
    if WATCHDOG_OK:
        try:
            watchdog.Start()
        except Exception:
            pass
    try:
        disp.RunLoop()
    finally:
        watcher.set()
        reader_cancelled.set()
        _stop_timer()
        _stop_update_timer()
        if watchdog is not None:
            try:
                watchdog.Stop()
            except Exception:
                pass
        if not closing[0]:   # already hidden by close_window when the close was explicit
            _hide_window('Window hide during cleanup')
        if reader_thread is not None:
            reader_thread.join(timeout=3)
