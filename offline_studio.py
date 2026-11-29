"""Single-file offline video editor for media selected by its owner.

The editor does not access account records, external sources, or publishing.
It can be launched with --gui or used for a single explicitly selected clip.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Thread

from quality import verify


VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.webm'}
DEFAULT_TIMEOUT = 600


def local_video(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in VIDEO_EXTENSIONS:
        raise ValueError('Выберите локальное видео MP4, MOV, MKV или WEBM')
    return path


def inspect_local(path):
    """Probe only selected local media, without network protocols."""
    path = local_video(path)
    executable = shutil.which('ffprobe')
    if not executable:
        raise RuntimeError('Не найден FFprobe')
    result = subprocess.run(
        [executable, '-v', 'error', '-protocol_whitelist', 'file,pipe',
         '-show_streams', '-show_format', '-of', 'json', str(path)],
        capture_output=True, check=True, text=True, encoding='utf-8', timeout=30,
    )
    data = json.loads(result.stdout)
    video = next((s for s in data.get('streams', []) if s.get('codec_type') == 'video'
                  and not s.get('disposition', {}).get('attached_pic')), None)
    try:
        duration = float(data['format']['duration'])
        width, height = int(video['width']), int(video['height'])
        index = int(video['index'])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('Файл не содержит корректного видео') from exc
    if not math.isfinite(duration) or duration <= 0 or not 16 <= min(width, height):
        raise ValueError('Некорректная длительность или разрешение')
    return dict(duration=duration, width=width, height=height, video_index=index,
                audio=any(s.get('codec_type') == 'audio' for s in data['streams']))


def render_local(source, destination, start, end, fit='contain', progress=lambda _: None):
    """Render one selected clip. Never overwrite an existing file."""
    source = local_video(source)
    destination = Path(destination).absolute()
    if destination.suffix.lower() != '.mp4' or not destination.parent.is_dir():
        raise ValueError('Укажите MP4 в существующей папке')
    if destination.exists() or destination.is_symlink() or source == destination.resolve():
        raise FileExistsError('Выходной файл уже существует; выберите другое имя')
    if not math.isfinite(start) or not math.isfinite(end) or not 0 <= start < end:
        raise ValueError('Некорректные границы фрагмента')
    if fit not in ('contain', 'crop'):
        raise ValueError('Некорректный режим кадрирования')

    executable = shutil.which('ffmpeg')
    if not executable:
        raise RuntimeError('Не найден FFmpeg')
    progress('Проверка исходника')
    info = inspect_local(source)
    if end - start < .5 or end > info['duration'] + .001 or end - start > 60:
        raise ValueError('Выберите фрагмент от 0,5 до 60 секунд в пределах исходника')
    duration = end - start
    if fit == 'contain':
        filters = 'scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black'
    else:
        filters = 'scale=1080:1920:force_original_aspect_ratio=increase:force_divisible_by=2,crop=1080:1920'
    with tempfile.TemporaryDirectory(prefix='.offline-render-', dir=destination.parent) as folder:
        temp = Path(folder) / 'result.mp4'
        progress('Монтаж и кодирование')
        result = subprocess.run(
            [executable, '-nostdin', '-hide_banner', '-v', 'error', '-y',
             '-protocol_whitelist', 'file,pipe', '-ss', str(start), '-i', str(source),
             '-t', str(duration), '-map', f"0:{info['video_index']}", '-map', '0:a:0?',
             '-vf', filters + ',setsar=1,fps=30', '-c:v', 'libx264', '-threads', '2',
             '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p',
             '-c:a', 'aac', '-movflags', '+faststart', str(temp)],
            capture_output=True, timeout=DEFAULT_TIMEOUT,
        )
        if result.returncode:
            detail = result.stderr.decode('utf-8', 'replace').strip()
            raise RuntimeError('FFmpeg: ' + (detail[-1000:] or str(result.returncode)))
        progress('Проверка готового файла')
        quality = verify(temp, duration, info['audio'])
        # An atomic hard link refuses to overwrite an output that appeared
        # between the initial check and export, including when two editors run.
        os.link(temp, destination)
    progress('Готово')
    return quality


def open_folder(folder):
    if os.name == 'nt':
        os.startfile(str(folder))
    else:
        tool = shutil.which('xdg-open') or shutil.which('open')
        if tool:
            subprocess.Popen([tool, str(folder)])


def run_gui():
    import queue
    import tkinter as tk
    from tkinter import filedialog, ttk, messagebox

    root = tk.Tk()
    root.title('ClipFactory — локальный монтаж')
    root.minsize(700, 400)
    frame = ttk.Frame(root, padding=24)
    frame.pack(fill='both', expand=True)
    frame.columnconfigure(1, weight=1)
    ttk.Label(frame, text='Локальная студия', font=('Segoe UI', 22, 'bold')).grid(row=0, column=0, columnspan=3, sticky='w')
    ttk.Label(frame, text='Выберите своё видео. Монтаж и экспорт выполняются на компьютере.').grid(row=1, column=0, columnspan=3, sticky='w', pady=(4, 18))
    source, destination, start, end = (tk.StringVar() for _ in range(4))
    start.set('0')
    end.set('15')
    fit = tk.StringVar(value='contain')
    status = tk.StringVar(value='Ожидание исходника')
    details = tk.StringVar(value='')
    messages = queue.Queue()
    busy = False

    def choose_source():
        path = filedialog.askopenfilename(filetypes=[('Видео', '*.mp4 *.mov *.mkv *.webm')])
        if path:
            source.set(path)
            destination.set(str(Path(path).with_name(Path(path).stem + '-vertical.mp4')))
            # Run probing away from the UI thread.
            set_busy(True)
            status.set('Чтение исходника...')
            def probe():
                try:
                    messages.put(('probe', inspect_local(path)))
                except Exception as exc:
                    messages.put(('error', str(exc)))
            Thread(target=probe, daemon=True).start()

    def choose_dest():
        path = filedialog.asksaveasfilename(defaultextension='.mp4', filetypes=[('MP4', '*.mp4')])
        if path:
            destination.set(path)

    widgets = []
    def field(row, label, variable, browse=None):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky='w', pady=6)
        entry = ttk.Entry(frame, textvariable=variable)
        entry.grid(row=row, column=1, sticky='ew', padx=8, pady=6)
        widgets.append(entry)
        if browse:
            button = ttk.Button(frame, text='Обзор', command=browse)
            button.grid(row=row, column=2)
            widgets.append(button)

    field(2, 'Исходник', source, choose_source)
    ttk.Label(frame, textvariable=details).grid(row=3, column=1, sticky='w', padx=8)
    field(4, 'Файл экспорта', destination, choose_dest)
    field(5, 'Начало (сек.)', start)
    field(6, 'Конец (сек.)', end)
    ttk.Label(frame, text='Кадрирование').grid(row=7, column=0, sticky='w', pady=6)
    select = ttk.Combobox(frame, textvariable=fit, values=('contain', 'crop'), state='readonly', width=18)
    select.grid(row=7, column=1, sticky='w', padx=8)
    widgets.append(select)
    ttk.Label(frame, text='contain — сохранить всё; crop — заполнить вертикальный кадр').grid(row=8, column=0, columnspan=3, sticky='w', pady=(0, 12))
    progress = ttk.Progressbar(frame, mode='indeterminate')
    progress.grid(row=9, column=0, columnspan=3, sticky='ew', pady=(8, 4))
    ttk.Label(frame, textvariable=status, wraplength=620).grid(row=10, column=0, columnspan=3, sticky='w')

    def set_busy(value):
        nonlocal busy
        busy = value
        for widget in widgets:
            widget.configure(state='disabled' if value else ('readonly' if widget is select else 'normal'))
        export.configure(state='disabled' if value else 'normal')
        if value:
            progress.start(12)
        else:
            progress.stop()

    def begin():
        try:
            args = (source.get(), destination.get(), float(start.get().replace(',', '.')),
                    float(end.get().replace(',', '.')), fit.get())
        except ValueError:
            messagebox.showerror('Ошибка', 'Введите числовое время в секундах.')
            return
        set_busy(True)
        def worker():
            try:
                result = render_local(*args, progress=lambda s: messages.put(('status', s)))
                messages.put(('done', result))
            except Exception as exc:
                messages.put(('error', str(exc)))
        Thread(target=worker, daemon=True).start()

    def poll():
        try:
            while True:
                kind, value = messages.get_nowait()
                if kind == 'status':
                    status.set(value)
                elif kind == 'probe':
                    details.set(f"{value['width']}×{value['height']} · {value['duration']:.2f} сек.")
                    end.set(f"{min(60, value['duration']):.3f}".rstrip('0').rstrip('.'))
                    status.set('Исходник готов')
                    set_busy(False)
                elif kind == 'done':
                    status.set(f"Готово: {value['width']}×{value['height']}, {value['duration']:.1f} сек.")
                    set_busy(False)
                elif kind == 'error':
                    status.set('Операция не выполнена')
                    set_busy(False)
                    messagebox.showerror('Ошибка', value)
        except queue.Empty:
            pass
        root.after(100, poll)

    def close():
        if busy:
            messagebox.showinfo('Выполняется операция', 'Дождитесь окончания текущей операции.')
        else:
            root.destroy()

    export = ttk.Button(frame, text='Экспортировать видео', command=begin)
    export.grid(row=11, column=0, columnspan=2, sticky='w', pady=(16, 0))
    ttk.Button(frame, text='Папка экспорта', command=lambda: open_folder(Path(destination.get()).absolute().parent)).grid(row=11, column=2, pady=(16, 0))
    root.protocol('WM_DELETE_WINDOW', close)
    root.after(100, poll)
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--inspect', type=Path)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--end', type=float)
    parser.add_argument('--fit', choices=('contain', 'crop'), default='contain')
    args = parser.parse_args()
    if args.gui:
        run_gui()
        return 0
    try:
        if args.inspect:
            result = inspect_local(args.inspect)
        elif args.source and args.output and args.end is not None:
            result = render_local(args.source, args.output, args.start, args.end, args.fit)
        else:
            parser.error('Specify --gui, --inspect FILE or --source FILE --output FILE --end SECONDS')
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'{exc}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
