"""Sustained native-WebView slider drag, including paints while the mouse is down."""
import argparse
import json
from pathlib import Path
import threading

import webview
from backend.main import create_window


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts/drag.json")
    args = parser.parse_args()
    window = create_window()
    errors = []

    def exercise():
        done, result = threading.Event(), []
        def callback(value):
            result.append(value)
            done.set()
        try:
            window.events.loaded.wait(20)
            window.evaluate_js("""(async()=>{
              const waitFor=p=>new Promise((resolve,reject)=>{const end=performance.now()+20000;const check=()=>p()?resolve():performance.now()>end?reject(Error('UI timeout')):requestAnimationFrame(check);check()});
              try {
                await waitFor(()=>document.querySelector('.optical-field canvas')?.dataset.ready==='true');
                const original=CanvasRenderingContext2D.prototype.drawImage;
                let paints=[], frameTimes=[], running=true,last=performance.now(),lastPaint=-1;
                CanvasRenderingContext2D.prototype.drawImage=function(...a){const out=original.apply(this,a);const now=performance.now();if(this.canvas.closest?.('.optical-field') && now-lastPaint>2){paints.push(now);lastPaint=now;}return out};
                const tick=now=>{frameTimes.push(now-last);last=now;if(running)requestAnimationFrame(tick)};requestAnimationFrame(tick);
                const results={};
                for(const mode of ['mono','white']) {
                  if(mode==='white'){[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='白光').click();await waitFor(()=>document.querySelector('.field-label').textContent.includes('SPECTRAL') && document.querySelector('.optical-field canvas').dataset.ready==='true' && !document.querySelector('.loading'));}
                  const parameter=document.querySelectorAll('.parameter')[mode==='mono'?0:1];
                  const handle=parameter.querySelector('.n-slider-handle'), rail=parameter.querySelector('.n-slider-rail');
                  const rect=rail.getBoundingClientRect(), h=handle.getBoundingClientRect();
                  paints=[];frameTimes=[];
                  handle.dispatchEvent(new MouseEvent('mousedown',{clientX:h.x+h.width/2,clientY:h.y+h.height/2,button:0,buttons:1,bubbles:true}));
                  const start=performance.now();let moves=0;
                  while(performance.now()-start<2000){const phase=(performance.now()-start)/2000;const f=.5+.4*Math.sin(phase*Math.PI*4);document.dispatchEvent(new MouseEvent('mousemove',{clientX:rect.x+rect.width*f,clientY:rect.y+rect.height/2,button:0,buttons:1,bubbles:true}));moves++;await new Promise(r=>setTimeout(r,8));}
                  const release=performance.now(), during=paints.filter(t=>t<release).length;
                  document.dispatchEvent(new MouseEvent('mouseup',{button:0,bubbles:true}));
                  await waitFor(()=>!document.querySelector('.loading') && document.querySelector('.optical-field canvas').dataset.ready==='true');
                  const sorted=[...frameTimes].sort((a,b)=>a-b);
                  results[mode]={durationMs:release-start,mouseMoves:moves,paintsWhileDragging:during,paintFps:during/(release-start)*1000,frameGapP95Ms:sorted[Math.floor(sorted.length*.95)],maxFrameGapMs:Math.max(...frameTimes),releaseToSettledMs:performance.now()-release};
                  if(during<5) throw Error('Continuous drag starved rendered frames');
                  const value=id=>Number(document.querySelector('#'+id+' input').value);
                  const p={wavelength:Number((value('wavelength')*1e-9).toPrecision(12)),curvature:value('curvature'),index:value('index'),gap:Number((value('gap')*1e-6).toPrecision(12)),extent:Number((value('extent')*1e-3).toPrecision(12)),visibility:value('visibility'),geometry:'paraxial',mode};
                  const expected=await window.pywebview.api.simulate(p), img=new Image();img.src=expected.image;await img.decode();
                  const buffer=document.createElement('canvas');buffer.width=buffer.height=1024;const ctx=buffer.getContext('2d');ctx.translate(512,512);ctx.imageSmoothingEnabled=false;
                  for(const [x,y] of [[1,1],[-1,1],[-1,-1],[1,-1]]){ctx.save();ctx.scale(x,y);ctx.drawImage(img,0,0);ctx.restore()}
                  const expectedPixels=ctx.getImageData(0,0,1024,1024).data;
                  const actualPixels=document.querySelector('.optical-field canvas').getContext('2d').getImageData(0,0,1024,1024).data;
                  if(!actualPixels.every((v,i)=>v===expectedPixels[i])) throw Error('Released slider does not match final frame');
                  results[mode].finalPixelsMatch=true;
                }
                running=false;CanvasRenderingContext2D.prototype.drawImage=original;return results;
              }catch(e){return {error:String(e)}}
            })()""", callback=callback)
            if not done.wait(90):
                raise TimeoutError("Drag benchmark timed out")
            if "error" in result[0]:
                raise RuntimeError(result[0]["error"])
            output = Path(args.output)
            output.parent.mkdir(exist_ok=True, parents=True)
            output.write_text(json.dumps(result[0], indent=2), encoding="utf-8")
            print(json.dumps(result[0], indent=2), flush=True)
        except Exception as e:
            errors.append(str(e))
            print(e, flush=True)
        finally:
            window.destroy()
    webview.start(exercise)
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
