"""Actual macOS WKWebView acceptance. Run: python -m scripts.desktop_smoke.

Uses real production assets, bridge and native rendering. No fixture/mock physics.
Only native save-dialog selection is substituted to allow unattended export checks.
"""
import json
from pathlib import Path
import threading
import traceback

import webview
from backend.main import create_window

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "artifacts"
SCREENSHOTS = ROOT / "docs" / "screenshots"
ARTIFACTS.mkdir(exist_ok=True)
SCREENSHOTS.mkdir(parents=True, exist_ok=True)
window = create_window()
errors = []


def async_js(script):
    event, value = threading.Event(), []
    def done(result):
        value.append(result)
        event.set()
    window.evaluate_js(f"(async () => {{try {{ {script} }} catch(e) {{return {{error: String(e)}}}} }})()", callback=done)
    if not event.wait(40):
        raise TimeoutError("Native JS callback timed out")
    if isinstance(value[0], dict) and "error" in value[0]:
        raise AssertionError(value[0]["error"])
    return value[0]


def snapshot(name):
    from AppKit import NSBitmapImageRep, NSBitmapImageFileTypePNG
    from PyObjCTools import AppHelper
    from webview.platforms.cocoa import BrowserView
    event = threading.Event()
    def capture():
        def finished(image, error):
            if error:
                errors.append(str(error))
            else:
                bitmap = NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
                png = bitmap.representationUsingType_properties_(NSBitmapImageFileTypePNG, {})
                png.writeToFile_atomically_(str(SCREENSHOTS / name), True)
            event.set()
        BrowserView.instances[window.uid].webview.takeSnapshotWithConfiguration_completionHandler_(None, finished)
    AppHelper.callAfter(capture)
    if not event.wait(20):
        raise TimeoutError("Native screenshot timed out")


def exercise():
    try:
        window.events.loaded.wait(20)
        async_js("""
          window.waitFor = (predicate) => new Promise((resolve,reject) => {
            const end = performance.now()+20000;
            function frame() { if(predicate()) resolve(true); else if(performance.now()>end) reject(Error('UI condition timed out')); else requestAnimationFrame(frame); }
            frame();
          });
          window.clickText = text => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim()===text); if(!b) throw Error('Missing button '+text); b.click(); };
          await waitFor(() => document.querySelector('.optical-field canvas') && document.querySelector('.engine-status').textContent.includes('已连接'));
          await document.fonts.ready;
          await new Promise(requestAnimationFrame);
          return true;
        """)
        snapshot("simulation-dark.png")
        results = async_js("""
          const canvas = document.querySelector('.optical-field canvas');
          const rect = canvas.getBoundingClientRect();
          if(Math.abs(rect.width-rect.height)>1) throw Error('Non-square optical canvas');
          const pixels = canvas.getContext('2d').getImageData(0,0,1024,1024).data;
          if(new Set(pixels).size<30) throw Error('No computed image');
          clickText('532');
          await waitFor(() => document.querySelector('.field-label').textContent.includes('532.0') && !document.querySelector('.loading'));
          if(document.querySelector('#wavelength input').value !== '532') throw Error('Parameter input mismatch');
          clickText('白光');
          await waitFor(() => document.querySelector('.field-label').textContent.includes('SPECTRAL') && !document.querySelector('.loading'));
          return {squareCanvas: true, numericalImage: true, wavelengthInteraction: true, whiteLight: true};
        """)
        snapshot("white-light.png")
        async_js("""
          clickText('重置');
          await waitFor(() => document.querySelector('.field-label').textContent.includes('589.3') && !document.querySelector('.loading'));
          clickText('虚拟测量');
          await waitFor(() => document.querySelector('.measurement-section'));
          const canvas = document.querySelector('.optical-field canvas'), r = canvas.getBoundingClientRect();
          canvas.dispatchEvent(new MouseEvent('click',{clientX:r.left+r.width*.68,clientY:r.top+r.height*.5,bubbles:true}));
          await new Promise(requestAnimationFrame);
          clickText('记录选中暗环');
          await waitFor(() => document.querySelector('.measurement-grid tbody').textContent.includes('-'));
          clickText('扫描数值暗环');
          await waitFor(() => document.querySelectorAll('.measurement-grid tbody tr').length>8);
          clickText('线性拟合');
          await waitFor(() => document.querySelector('.fit-results'));
          const result = document.querySelector('.fit-results').textContent;
          if(!result.includes('0.999')) throw Error('Fit quality: '+result);
          document.querySelector('.measurement-section').scrollIntoView({block:'end'});
          await new Promise(requestAnimationFrame);
          return true;
        """)
        snapshot("measurement.png")
        # Save dialog path selection only; the frontend and Api export code run unchanged.
        window.create_file_dialog = lambda *a, **kw: [str(ARTIFACTS / kw["save_filename"])]
        async_js("""
          clickText('导出测量 CSV'); await waitFor(() => document.querySelector('.notice'));
          clickText('保存拟合图'); await waitFor(() => document.querySelector('.notice')?.textContent.includes('fit.png'));
          clickText('保存拟合结果'); await waitFor(() => document.querySelector('.notice')?.textContent.includes('fit.json'));
          clickText('导出实验'); await waitFor(() => document.querySelector('.notice')?.textContent.includes('experiment.json'));
          document.querySelector('[aria-label="保存干涉图 PNG"]').click();
          await waitFor(() => document.querySelector('.notice')?.textContent.includes('interference.png'));
          clickText('理论验证'); await waitFor(() => document.querySelectorAll('.pass').length===6);
          if(document.querySelector('.failed')) throw Error('Physics validation failed');
          window.scrollTo(0,0); await new Promise(requestAnimationFrame);
          return true;
        """)
        snapshot("validation.png")
        async_js("""
          clickText('干涉仿真');
          document.querySelector('[aria-label="切换深浅主题"]').click();
          await waitFor(() => document.documentElement.dataset.theme==='light' && document.querySelector('.optical-field'));
          await new Promise(resolve => setTimeout(resolve, 400));
          return true;
        """)
        snapshot("simulation-light.png")
        window.resize(1050, 740)
        async_js("""
          await waitFor(() => window.innerWidth<=1050);
          if(document.documentElement.scrollWidth>window.innerWidth+2) throw Error('Horizontal layout overflow');
          const r = document.querySelector('.optical-field canvas').getBoundingClientRect();
          if(Math.abs(r.width-r.height)>1) throw Error('Resized canvas is non-square');
          document.querySelector('[aria-label="切换深浅主题"]').click();
          return true;
        """)
        exports = list(ARTIFACTS.glob("NewtonLab-*"))
        assert len(exports) == 5 and all(p.stat().st_size > 100 for p in exports)
        results.update(manualReading=True, autoReading=True, linearFit=True, exports=5,
                       validationCases=6, themeSwitch=True, resize=True, renderer="macOS WKWebView",
                       saveDialog="path selection substituted; native dialog UI not automated")
        (ARTIFACTS / "desktop-smoke.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(json.dumps(results, indent=2), flush=True)
    except Exception:
        errors.append(traceback.format_exc())
        print(errors[-1], flush=True)
    finally:
        window.destroy()


webview.start(exercise)
if errors:
    raise SystemExit(1)
