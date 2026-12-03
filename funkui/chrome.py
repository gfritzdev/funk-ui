"""Rasterise an HTML page to an RGBA image with headless Chrome."""
import os
import subprocess
import tempfile

from .images import read_png

CHROME = os.environ.get('FUNKUI_CHROME', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')


def render(html_path, width, height, out_png=None):
    """Screenshot html_path at width x height CSS pixels on a transparent page."""
    tmp = out_png or tempfile.mktemp(suffix='.png')
    cmd = [CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
           '--force-device-scale-factor=1', '--default-background-color=00000000',
           f'--window-size={width},{height}', '--virtual-time-budget=4000', f'--screenshot={tmp}',
           'file://' + os.path.abspath(html_path)]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0 or not os.path.exists(tmp):
        raise RuntimeError(f'Chrome failed for {html_path}: exit {res.returncode}\n{res.stderr.decode()[-600:]}')
    img = read_png(tmp)
    if out_png is None:
        os.remove(tmp)
    if (img.w, img.h) != (width, height):
        raise RuntimeError(f'{html_path}: rendered {img.w}x{img.h}, expected {width}x{height}')
    return img


def dump_dom(html_path):
    cmd = [CHROME, '--headless=new', '--disable-gpu', '--allow-file-access-from-files',
           '--virtual-time-budget=4000', '--dump-dom', 'file://' + os.path.abspath(html_path)]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f'Chrome failed for {html_path}: exit {res.returncode}')
    return res.stdout.decode('utf-8', 'replace')
