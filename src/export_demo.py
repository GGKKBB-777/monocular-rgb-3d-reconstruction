"""Export the small-box case from a completed full run as a single offline HTML file."""
import base64
import json
from pathlib import Path
import sys

def export(run, output):
    def read(name):
        return (run / name).read_text(encoding="utf8")
    def js(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    row = next(r for r in json.loads(read("summary.json")) if r["case"] == "small")
    cameras = json.loads(read("inputs/small/cameras.json"))
    files = ["results/small/" + name for name in ("surface.ply", "points.ply", "metrics.json")]
    files += ["inputs/small/cameras.json", "metrics.csv"]
    for m in cameras:
        files.extend([prefix + m["file"] for prefix in ("inputs/small/", "results/small/views/")])
    payload = {name: base64.b64encode((run / name).read_bytes()).decode() for name in files}
    head = "const results=" + js([row]) + ",cameras=" + js(cameras) + ",payload=" + js(payload) + ";\n"
    head += """
const cache={};
function asset(name){
 if(!cache[name]){
  const ext=name.split('.').pop();
  const type={png:'image/png',csv:'text/csv',json:'application/json'}[ext]||'application/octet-stream';
  cache[name]=URL.createObjectURL(new Blob([dec(payload[name])],{type}));
 }
 return cache[name];
}
"""
    page = read("index.html")
    page = page[:page.index('<section id="diag">')] + page[page.index('<p class="legend muted">'):]
    page = page.replace("14 组独立实验", "小纸盒 · 离线样例").replace("全部实验 ↓", "样例指标 ↓")
    page = page.replace('href="metrics.csv"', 'id="csv" download="metrics.csv"').replace("下载指标 CSV", "下载 14 组指标 CSV")
    page = page.replace("点选任意行切换模型。", "本页内置小纸盒的 48 帧图像和重建数据。")
    viewer = read("viewer.js")
    viewer = viewer.replace("input()+'/'+m.file;", "asset(input()+'/'+m.file);")
    viewer = viewer.replace("root()+'/views/'+m.file;", "asset(root()+'/views/'+m.file);")
    start = viewer.index(" $('links').innerHTML=")
    stop = viewer.index("\n}", start)
    viewer = viewer[:start] + """
 $('csv').href=asset('metrics.csv');
 $('links').replaceChildren();
 for(const [name,text] of [[root()+'/surface.ply','网格 PLY'],[root()+'/points.ply','点云 PLY'],
   [root()+'/metrics.json','实验指标'],[input()+'/cameras.json','相机参数']]){
   const a=document.createElement('a');a.href=asset(name);a.textContent=text;
   a.download=name.split('/').pop();$('links').appendChild(a);
 }
 frame();
 """ + read("web/small.js") + viewer[stop:]
    html = page[:page.index('<script src="web/index.js">')] + '<script>\n' + viewer.split("results.forEach((r,i)=>{")[0]
    html += head + "results.forEach((r,i)=>{" + viewer.split("results.forEach((r,i)=>{")[1] + '\n</script></body></html>'
    output.write_text(html, encoding="utf8")
    print(output, output.stat().st_size)
if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
