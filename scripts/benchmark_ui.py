"""Measure real desktop click-to-paint latency and longest animation-frame gap.

python -m scripts.benchmark_ui --output artifacts/performance-before.json
Uses the production window, bridge and renderer; works before and after native migration.
"""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import statistics
import threading
import time
import traceback

import webview
from backend.api import Api
from backend.main import create_window
from backend.physics.model import Parameters


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts/performance.json")
    args = parser.parse_args()
    result = {}
    for mode in ("mono", "white"):
        samples = []
        payload = None
        for i in range(12):
            start = time.perf_counter()
            payload = Api().simulate(asdict(Parameters(mode=mode, wavelength=(532 + i) * 1e-9)))
            samples.append((time.perf_counter() - start) * 1000)
        start = time.perf_counter()
        encoded = json.dumps(payload)
        result[mode] = {"backendMedianMs": statistics.median(samples[2:]),
                        "jsonEncodeMs": (time.perf_counter() - start) * 1000,
                        "jsonBytes": len(encoded.encode())}
    window = create_window()
    errors = []

    def exercise():
        try:
            window.events.loaded.wait(20)
            done, values = threading.Event(), []
            def callback(value):
                values.append(value)
                done.set()
            window.evaluate_js("""(async () => {
              const waitFor = predicate => new Promise((resolve,reject) => {
                const deadline=performance.now()+20000;
                const check=()=>predicate()?resolve():performance.now()>deadline?reject(Error('UI timeout')):requestAnimationFrame(check);
                check();
              });
              const click = text => [...document.querySelectorAll('button')].find(b=>b.textContent.trim()===text).click();
              try {
                await waitFor(()=>document.querySelector('.optical-field canvas') && document.querySelector('.engine-status').textContent.includes('已连接'));
                const timings={}, bridge=window.pywebview.api, original=bridge.simulate;
                let frameTimes=[], running=true, last=performance.now(), painted=0;
                const tick=now=>{frameTimes.push(now-last);last=now;if(running) requestAnimationFrame(tick)};
                requestAnimationFrame(tick);
                // Instrument both old putImageData and new drawImage without changing production code.
                for(const method of ['putImageData','drawImage']) {
                  const originalDraw=CanvasRenderingContext2D.prototype[method];
                  CanvasRenderingContext2D.prototype[method]=function(...args) {
                    const value=originalDraw.apply(this,args);
                    if(this.canvas.closest?.('.optical-field')) painted=performance.now();
                    return value;
                  };
                }
                for(const mode of ['mono','white']) {
                  if(mode==='white') {click('白光'); await waitFor(()=>document.querySelector('.field-label').textContent.includes('SPECTRAL') && !document.querySelector('.loading'));}
                  const samples=[];
                  for(let i=0;i<8;i++) {
                    const label=i%2?'632.8':'532';
                    if(mode==='white') {
                      const input=document.querySelector('#curvature input');
                      const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
                      var change=()=>{setter.call(input,i%2?'1':'1.2');input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));input.blur()};
                    } else {var change=()=>click(label);}
                    frameTimes=[];
                    let bridgeMs=0;
                    bridge.simulate=async(...args)=>{const t=performance.now();const value=await original(...args);bridgeMs=performance.now()-t;return value};
                    const start=performance.now();
                    change();
                    await waitFor(()=>painted>start && !document.querySelector('.loading'));
                    await new Promise(requestAnimationFrame);
                    samples.push({clickToPaintMs:painted-start,settledMs:performance.now()-start,bridgeMs,maxFrameGapMs:Math.max(...frameTimes)});
                  }
                  timings[mode]=samples;
                }
                running=false;
                bridge.simulate=original;
                return timings;
              } catch(e) {return {error:String(e)}}
            })()""", callback=callback)
            if not done.wait(240):
                raise TimeoutError("Benchmark did not finish")
            if "error" in values[0]:
                raise RuntimeError(values[0]["error"])
            for mode, samples in values[0].items():
                result[mode]["uiSamples"] = samples
                result[mode]["uiMedian"] = {key: statistics.median(s[key] for s in samples) for key in samples[0]}
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps({m: {k: v for k, v in r.items() if k != "uiSamples"} for m, r in result.items()}, indent=2), flush=True)
        except Exception:
            errors.append(traceback.format_exc())
            print(errors[-1], flush=True)
        finally:
            window.destroy()
    webview.start(exercise)
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
