"""ARGUS System desktop interface. Workers never touch Tk widgets."""
from __future__ import annotations
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
import queue
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import __version__
from . import monitor, management, storage, benchmarks, fps

BG="#0b101a"; PANEL="#101b29"; BORDER="#26384c"; TEXT="#eaf3ff"
MUTED="#9aafc6"; ACCENT="#5ee2b5"; BLUE="#80adff"; AMBER="#f4c16d"

class DashboardCard(tk.Frame):
    def __init__(self, parent, label, color):
        super().__init__(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        self.color=color
        tk.Label(self,text=label,bg=PANEL,fg=MUTED,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=15,pady=(12,1))
        self.value=tk.Label(self,text="—",bg=PANEL,fg=TEXT,font=("Segoe UI",27,"bold"))
        self.value.pack(anchor="w",padx=15)
        self.detail=tk.Label(self,text="Waiting for data",bg=PANEL,fg=MUTED,font=("Segoe UI",9))
        self.detail.pack(anchor="w",padx=15,pady=(0,5))
        self.canvas=tk.Canvas(self,height=64,bg=PANEL,highlightthickness=0)
        self.canvas.pack(fill="x",padx=15,pady=(0,12))
        self.points=deque(maxlen=90);self.last_sample=None
        self.canvas.bind("<Configure>",lambda _:self.draw())
    def update(self,value,detail,sample=None):
        self.value.configure(text="—" if value is None else f"{value:.0f}%")
        self.detail.configure(text=detail)
        if value is not None and (sample is None or sample!=self.last_sample):self.points.append(value)
        self.last_sample=sample
        self.draw()
    def draw(self):
        c=self.canvas;c.delete("all");w=max(1,c.winfo_width());h=max(1,c.winfo_height())
        for y in (h/4,h/2,3*h/4):c.create_line(0,y,w,y,fill=BORDER)
        if len(self.points)>1:
            coords=[]
            for i,v in enumerate(self.points):coords.extend((i*w/(len(self.points)-1),h-3-v*(h-6)/100))
            c.create_line(*coords,fill=self.color,width=2)

class App:
    def __init__(self, root, smoke=False):
        self.root=root
        root.title("ARGUS System | "+__version__)
        root.geometry("1180x770");root.minsize(880,620);root.configure(bg=BG)
        self.pool=ThreadPoolExecutor(max_workers=4)
        self.pending=set();self.results=queue.Queue();self.closing=False
        self.driver_data=[];self.fast={};self.slow={};self.frame=None;self.last_fast_sample=None;self.last_slow_sample=None;self.startup=[];self.power=[];self.overlay=None
        self.capture_path="";self.capture_generation=0;self.capture_app=tk.StringVar();self.capture_status=tk.StringVar(value="No capture selected")
        self.status=tk.StringVar(value="Ready");self.cancel_scan=False
        self.pages={};self.nav={}
        self.style()
        self.shell=tk.Frame(root,bg=BG);self.shell.pack(fill="both",expand=True)
        left=tk.Frame(self.shell,bg=PANEL,width=205);left.pack(side="left",fill="y");left.pack_propagate(False)
        tk.Label(left,text="◈ ARGUS",bg=PANEL,fg=ACCENT,font=("Segoe UI",22,"bold")).pack(anchor="w",padx=20,pady=(25,0))
        tk.Label(left,text="SYSTEM INTELLIGENCE",bg=PANEL,fg=MUTED,font=("Segoe UI",9,"bold")).pack(anchor="w",padx=20,pady=(0,25))
        self.body=tk.Frame(self.shell,bg=BG);self.body.pack(side="left",fill="both",expand=True,padx=23,pady=18)
        self.host=tk.Frame(self.body,bg=BG);self.host.pack(fill="both",expand=True)
        for name in ("Overview","Hardware","Storage","Startup apps","Benchmarks","Gaming & FPS","Settings"):
            button=tk.Button(left,text=name,command=lambda n=name:self.select(n),bg=PANEL,fg=TEXT,activebackground=BORDER,activeforeground=ACCENT,
                             borderwidth=0,anchor="w",padx=20,pady=13,font=("Segoe UI",11,"bold"),cursor="hand2")
            button.pack(fill="x");self.nav[name]=button
            self.pages[name]=tk.Frame(self.host,bg=BG)
        tk.Label(left,text=f"v{__version__} • Windows",bg=PANEL,fg=MUTED).pack(side="bottom",anchor="w",padx=20,pady=15)
        tk.Label(self.body,textvariable=self.status,bg=BG,fg=MUTED,anchor="w").pack(fill="x",pady=(10,0))
        self.build();self.select("Overview")
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(100,self.poll)
        if smoke:
            root.after(700,self.smoke)
        else:
            root.after(50,self.tick_fast);root.after(100,self.tick_slow);root.after(100,self.tick_fps)

    def style(self):
        s=ttk.Style(self.root);s.theme_use("clam")
        s.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=TEXT,bordercolor=BORDER,rowheight=28,font=("Segoe UI",10))
        s.configure("Treeview.Heading",background=BORDER,foreground=TEXT,font=("Segoe UI",10,"bold"),padding=7)
        s.map("Treeview",background=[("selected","#27596b")],foreground=[("selected",TEXT)])
        s.configure("TCombobox",fieldbackground=PANEL,background=BORDER,foreground=TEXT,arrowcolor=TEXT)
    def header(self,p,title,sub):
        tk.Label(p,text=title,bg=BG,fg=TEXT,font=("Segoe UI",25,"bold")).pack(anchor="w")
        self.note(p,sub)
    def note(self,p,text):
        label=tk.Label(p,text=text,bg=BG,fg=MUTED,font=("Segoe UI",10),justify="left",anchor="w",wraplength=780)
        label.pack(fill="x",pady=(3,11));return label
    def button(self,p,text,fn):
        b=tk.Button(p,text=text,command=fn,bg="#163c3e",fg=ACCENT,activebackground="#245455",activeforeground=TEXT,
                    relief="flat",padx=13,pady=8,cursor="hand2",font=("Segoe UI",10,"bold"))
        b.pack(side="left",padx=(0,8),pady=5);return b
    def bar(self,p):
        f=tk.Frame(p,bg=BG);f.pack(fill="x",pady=4);return f
    def table(self,p,columns,height=8):
        f=tk.Frame(p,bg=BG);f.pack(fill="both",expand=True,pady=7)
        tree=ttk.Treeview(f,columns=columns,show="headings",height=height,selectmode="browse")
        scroll=ttk.Scrollbar(f,orient="vertical",command=tree.yview)
        horizontal=ttk.Scrollbar(f,orient="horizontal",command=tree.xview)
        tree.configure(yscrollcommand=scroll.set,xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom",fill="x");scroll.pack(side="right",fill="y")
        tree.pack(side="left",fill="both",expand=True)
        for col in columns:tree.heading(col,text=col);tree.column(col,width=280 if col in ("Command","Device","GPU adapter") else 125,minwidth=95,stretch=True)
        return tree
    def fill(self,tree,rows):
        rows=list(rows)
        old=tree.get_children()
        if len(old)==len(rows) and all(tuple(map(str,tree.item(i,"values")))==tuple(map(str,row)) for i,row in zip(old,rows)):
            return
        selected=tree.selection()
        selected_value=tree.item(selected[0],"values") if selected else None
        position=tree.yview()[0] if old else 0
        tree.delete(*old)
        for i,row in enumerate(rows):
            item=tree.insert("", "end",iid=str(i),values=row)
            if selected_value and tuple(map(str,row))==tuple(map(str,selected_value)):
                tree.selection_set(item)
        tree.yview_moveto(position)
    def select(self,name):
        for key,page in self.pages.items():page.pack_forget();self.nav[key].configure(bg=BORDER if key==name else PANEL,fg=ACCENT if key==name else TEXT)
        self.pages[name].pack(fill="both",expand=True)
        if not self.closing:
            if name=="Startup apps" and not self.startup:self.submit("startup",management.startup_entries)
            if name=="Gaming & FPS" and not self.power:self.submit("plans",management.plans)
    def build(self):
        p=self.pages["Overview"];self.header(p,"System overview","Live resource utilisation and hardware status")
        row=tk.Frame(p,bg=BG);row.pack(fill="x",pady=10)
        self.cards=[]
        for title,color in (("CPU USAGE",ACCENT),("GPU USAGE",BLUE),("MEMORY",AMBER)):
            card=DashboardCard(row,title,color);card.pack(side="left",fill="both",expand=True,padx=(0,10));self.cards.append(card)
        self.overview_info=self.note(p,"Collecting system information…")
        self.overview_temp=self.note(p,"Temperature sensors: waiting for provider")
        self.overview_fps=self.note(p,"FPS: connect a live PresentMon CSV in Gaming & FPS")
        tk.Label(p,text="Storage volumes",bg=BG,fg=TEXT,font=("Segoe UI",15,"bold")).pack(anchor="w")
        self.overview_disks=self.table(p,("Volume","Used","Free","Capacity","Usage"),3)
        self.core_table=self.table(p,("Logical processor","Usage"),4)
        p=self.pages["Hardware"];self.header(p,"Hardware & drivers","GPU adapters, live temperatures and installed Windows drivers")
        self.hardware_note=self.note(p,"Readings depend on available hardware providers.")
        self.gpu_table=self.table(p,("GPU adapter","Load","VRAM","Driver","Source"),3)
        self.temp_table=self.table(p,("Temperature sensor","°C","Provider"),5)
        search_bar=self.bar(p)
        self.button(search_bar,"Load installed drivers",lambda:self.submit("drivers",monitor.drivers))
        self.driver_filter=tk.StringVar()
        tk.Label(search_bar,text="Filter:",bg=BG,fg=MUTED).pack(side="left",padx=5)
        tk.Entry(search_bar,textvariable=self.driver_filter,bg=PANEL,fg=TEXT,insertbackground=TEXT).pack(side="left",fill="x",expand=True)
        self.driver_filter.trace_add("write",lambda *_:self.filter_drivers())
        self.driver_table=self.table(p,("Device","Driver version","Provider"),7)
        p=self.pages["Storage"];self.header(p,"Storage analysis","Inspect disk usage and find large folders without modifying files.")
        self.storage_disks=self.table(p,("Volume","Used","Free","Capacity","Usage"),4)
        bar=self.bar(p);self.button(bar,"Analyse folder",self.scan);self.button(bar,"Cancel scan",lambda:setattr(self,"cancel_scan",True))
        self.scan_info=self.note(p,"Choose a folder to scan. Reads file sizes only; scans are bounded.")
        self.scan_table=self.table(p,("Folder","Size"),10)
        p=self.pages["Startup apps"];self.header(p,"Startup applications","Review registry and Startup folder entries. Only current-user Run values can be modified.")
        bar=self.bar(p);self.button(bar,"Refresh",lambda:self.submit("startup",management.startup_entries));self.button(bar,"Disable selected",lambda:self.startup_change(False));self.button(bar,"Restore selected",lambda:self.startup_change(True))
        self.startup_tree=self.table(p,("Name","Scope","State","Command"),14)
        self.note(p,"ARGUS stores an exact recovery copy before disabling a startup entry; all-users and folder entries are read-only.")
        p=self.pages["Benchmarks"];self.header(p,"Hardware benchmarking","Run a short CPU, RAM and temporary-file storage benchmark.")
        self.note(p,"Close demanding apps first. Results are relative ARGUS v1 scores; storage reads can be cached. No overclocking or GPU stress test.")
        bench_bar=self.bar(p)
        self.button(bench_bar,"Run benchmark suite",self.benchmark)
        self.button(bench_bar,"Export benchmark results",self.export_benchmarks)
        self.benchmark_results={}
        self.bench_table=self.table(p,("Test","Result"),7)
        self.bench_note=self.note(p,"No benchmark yet.")
        p=self.pages["Gaming & FPS"];self.header(p,"Gaming profiles & FPS","Switch installed Windows power plans and view desktop or borderless-game telemetry.")
        tk.Label(p,text="POWER PROFILE",bg=BG,fg=MUTED,font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(10,0))
        self.plan_combo=ttk.Combobox(p,state="readonly");self.plan_combo.pack(fill="x",pady=8)
        bar=self.bar(p);self.button(bar,"Refresh plans",lambda:self.submit("plans",management.plans));self.button(bar,"Apply profile",self.apply_plan);self.button(bar,"Restore previous",self.revert)
        self.note(p,"Profiles use existing Windows power plans only; battery usage and heat may increase.")
        tk.Label(p,text="LIVE FRAME TELEMETRY",bg=BG,fg=MUTED,font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(18,0))
        self.note(p,"Start an external PresentMon capture with per-frame CSV output, then select the live file. For consistent results, enter the game's exact Application/ProcessName (e.g. game.exe).")
        bar=self.bar(p);self.button(bar,"Connect capture CSV",self.connect_capture);self.button(bar,"Disconnect",self.disconnect_capture);self.button(bar,"Toggle overlay",self.toggle_overlay)
        entry=tk.Entry(p,textvariable=self.capture_app,bg=PANEL,fg=TEXT,insertbackground=TEXT,relief="flat",font=("Segoe UI",11));entry.pack(fill="x",ipady=8,pady=7)
        tk.Label(p,textvariable=self.capture_status,bg=PANEL,fg=ACCENT,anchor="w",wraplength=760,padx=15,pady=15,font=("Segoe UI",14,"bold")).pack(fill="x",pady=8)
        self.note(p,"Overlay is always-on-top, movable and non-injecting. Exclusive full-screen games may cover it. FPS is unavailable when the capture is stale or unsupported.")
        p=self.pages["Settings"];self.header(p,"Settings & about","ARGUS Intelligence • Developed by Thomas Melody")
        self.note(p,f"ARGUS System {__version__} | Python desktop app\nAll information is processed locally. No telemetry uploads.\nGPU temperature: NVIDIA SMI or LibreHardwareMonitor WMI. CPU temperature: LibreHardwareMonitor WMI. No fabricated readings.")
        self.button(self.bar(p),"Export latest telemetry",self.export)
        self.note(p,"GitHub Actions produces a portable Windows executable. Full hardware integration requires an actual compatible Windows PC.")
    def submit(self,key,fn):
        if self.closing or key in self.pending:return
        self.pending.add(key)
        if key not in ("fast","slow","fps"):self.status.set("Working: "+key)
        def work():
            try:self.results.put((key,fn(),None))
            except Exception as exc:self.results.put((key,None,str(exc)))
        self.pool.submit(work)
    def tick_fast(self):
        if self.closing:return
        self.submit("fast",monitor.fast_snapshot);self.root.after(1000,self.tick_fast)
    def tick_slow(self):
        if self.closing:return
        self.submit("slow",monitor.slow_snapshot);self.root.after(6000,self.tick_slow)
    def tick_fps(self):
        if self.closing:return
        path=self.capture_path;name=self.capture_app.get().strip()
        generation=self.capture_generation
        if path:self.submit("fps",lambda:(generation,path,name,fps.read_live(path,name or None)))
        self.root.after(1000,self.tick_fps)
    def poll(self):
        if self.closing:return
        while True:
            try:key,data,error=self.results.get_nowait()
            except queue.Empty:break
            self.pending.discard(key)
            if error:
                if key not in ("fast","slow","fps"):messagebox.showwarning("ARGUS System",error)
                self.status.set(f"{key}: {error}")
                if key=="slow":self.slow={};self.refresh_hardware();self.refresh_dashboard()
                if key=="fps":self.frame=None;self.update_fps()
                if key=="fast":
                    self.fast={}
                    self.cards[0].update(None,"CPU source unavailable")
                    self.cards[2].update(None,"Memory source unavailable")
                    self.overview_info.configure(text="System data temporarily unavailable")
                    self.update_overlay()
                continue
            if key=="fast":self.fast=data;self.refresh_dashboard()
            elif key=="slow":self.slow=data;self.refresh_hardware();self.refresh_dashboard()
            elif key=="fps":
                generation,path,name,reading=data
                if generation==self.capture_generation and path==self.capture_path and name==self.capture_app.get().strip():
                    self.frame=reading;self.update_fps()
            elif key=="drivers":self.driver_data=data;self.filter_drivers()
            elif key=="startup":self.startup=data;self.fill(self.startup_tree,[(x["name"],x["scope"],x["state"],x["command"]) for x in data])
            elif key=="startup change":self.submit("startup",management.startup_entries)
            elif key=="scan":
                self.fill(self.scan_table,[(name,monitor.bytes_text(size)) for name,size in data["sizes"]])
                self.scan_info.configure(text=f"{data['files']:,} files • {data['errors']} access errors • "+("Partial scan (limit or cancelled)" if data["truncated"] else "Completed"))
            elif key=="benchmark":
                self.benchmark_results=data;self.fill(self.bench_table,list(data.items()));self.bench_note.configure(text="Completed. Scores are comparable only with the same workload/version.")
            elif key=="plans":
                self.power=data;self.plan_combo.configure(values=[p["name"]+(" (active)" if p["active"] else "") for p in data])
                if data:self.plan_combo.current(next((i for i,p in enumerate(data) if p["active"]),0))
                else:self.plan_combo.set("No Windows plans found")
            elif key=="profile":self.submit("plans",management.plans)
            if key not in ("fast","slow","fps"):self.status.set("Completed: "+key)
        self.root.after(100,self.poll)
    def filter_drivers(self):
        term=self.driver_filter.get().strip().casefold()
        rows=[(x.get("DeviceName",""),x.get("DriverVersion",""),x.get("DriverProviderName","")) for x in self.driver_data]
        self.fill(self.driver_table,[row for row in rows if term in " ".join(str(v) for v in row).casefold()])
    def refresh_hardware(self):
        self.fill(self.gpu_table,[(g["name"],f"{g['load']:.0f}%" if g.get("load") is not None else "—", f"{g['vram_used']:.0f} / {g['vram_total']:.0f} MiB" if g.get("vram_used") is not None and g.get("vram_total") is not None else "—",g.get("driver") or "—",g["source"]) for g in self.slow.get("gpus",[])])
        self.fill(self.temp_table,[(n,f"{v:.1f}",s) for n,v,s in self.slow.get("sensors",[])])
        self.hardware_note.configure(text="Temperature sensors available" if self.slow.get("sensors") else "Temperature data unavailable. Run LibreHardwareMonitor with its WMI sensor provider.")
    def refresh_dashboard(self):
        f=self.fast;s=self.slow
        if f:
            self.cards[0].update(f["cpu"],f"{f['cores']} threads • "+(f"{f['clock']:.0f} MHz" if f["clock"] is not None else "Clock unavailable"),f.get("time"))
            self.cards[2].update(f["ram"],f"{monitor.bytes_text(f['ram_used'])} / {monitor.bytes_text(f['ram_total'])}",f.get("time"))
            self.overview_info.configure(text=f"{f['machine']} • {f['os']} • Uptime {f['uptime']/3600:.1f} h")
            rows=[(mount,monitor.bytes_text(used),monitor.bytes_text(max(0,total-used)),monitor.bytes_text(total),f"{percent:.1f}%") for mount,used,total,percent in f["drives"]]
            self.fill(self.overview_disks,rows);self.fill(self.storage_disks,rows)
            self.fill(self.core_table,[(f"CPU {i}",f"{load:.1f}%") for i,load in enumerate(f.get("cpu_per_core",[]))])
        self.cards[1].update(s.get("gpu_load"),s.get("gpu_source","Waiting for sensor"),s.get("time"))
        self.overview_temp.configure(text="Temperature: "+(" | ".join(f"{n}: {v:.1f}°C" for n,v,_ in s.get("sensors",[])[:4]) or "No supported provider detected"))
        self.update_overlay()
    def update_fps(self):
        value = self.frame
        text=f"{value['application']}  •  {value['fps']} FPS  •  {value['frame_ms']} ms" if value else "FPS unavailable — waiting for fresh, supported capture"
        if not self.capture_path:text="No capture selected"
        if value and value.get("low_1pct_fps") is not None:
            text+=f"  •  1% low {value['low_1pct_fps']} FPS"
        self.capture_status.set(text);self.overview_fps.configure(text=text);self.update_overlay()
    def connect_capture(self):
        filename=filedialog.askopenfilename(title="Select PresentMon live CSV",filetypes=[("CSV files","*.csv")])
        if filename:self.capture_generation+=1;self.capture_path=filename;self.frame=None;self.update_fps()
    def disconnect_capture(self):
        self.capture_generation+=1;self.capture_path="";self.frame=None;self.update_fps()
    def toggle_overlay(self):
        if self.overlay and self.overlay.winfo_exists():
            self.overlay.destroy();self.overlay=None;return
        self.overlay=tk.Toplevel(self.root);self.overlay.title("ARGUS Overlay");self.overlay.configure(bg=PANEL)
        self.overlay.attributes("-topmost",True);self.overlay.geometry("340x145+30+30")
        self.overlay_label=tk.Label(self.overlay,bg=PANEL,fg=ACCENT,font=("Consolas",11,"bold"),justify="left")
        self.overlay_label.pack(fill="both",expand=True,padx=10,pady=8);self.update_overlay()
    def update_overlay(self):
        if not self.overlay or not self.overlay.winfo_exists():return
        f,s=self.fast,self.slow
        def pct(v):return "—" if v is None else f"{v:.0f}%"
        text=f"ARGUS SYSTEM\nCPU {pct(f.get('cpu'))}   GPU {pct(s.get('gpu_load'))}\nRAM {pct(f.get('ram'))}   FPS {self.frame['fps'] if self.frame else '—'}"
        if self.frame:
            text+=f"\nFrame {self.frame['frame_ms']} ms"
            if self.frame.get("low_1pct_fps") is not None:text+=f" | 1% low {self.frame['low_1pct_fps']}"
        self.overlay_label.configure(text=text)
    def scan(self):
        if "scan" in self.pending:
            self.status.set("A scan is already running. Cancel it before starting another.");return
        directory=filedialog.askdirectory()
        if directory:
            self.cancel_scan=False;self.submit("scan",lambda:storage.scan_folder(directory,cancelled=lambda:self.cancel_scan or self.closing))
    def startup_change(self,enabled):
        selected=self.startup_tree.selection()
        if not selected:return
        entry=self.startup[int(selected[0])]
        if not entry["editable"] or entry["state"]!=("Disabled" if enabled else "Enabled"):
            messagebox.showinfo("Startup apps","Choose an editable entry in the appropriate state.");return
        if messagebox.askyesno("Confirm",f"{'Restore' if enabled else 'Disable'} {entry['name']}?"):
            self.submit("startup change",lambda:management.set_startup(entry,enabled))
    def benchmark(self):
        if messagebox.askyesno("Benchmark","Run a short CPU/RAM and 32 MiB temporary-file test?"):
            self.submit("benchmark",benchmarks.run_suite)
    def export_benchmarks(self):
        if not self.benchmark_results:
            messagebox.showinfo("Benchmarks","Run a benchmark first.");return
        path=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if path:
            try:
                with open(path,"w",newline="",encoding="utf-8") as out:
                    writer=csv.writer(out);writer.writerow(["Test","MiB/s"]);writer.writerows(self.benchmark_results.items())
                self.status.set("Benchmark results exported.")
            except OSError as exc:messagebox.showerror("Export",str(exc))
    def apply_plan(self):
        i=self.plan_combo.current()
        if 0<=i<len(self.power) and messagebox.askyesno("Power profile",f"Activate {self.power[i]['name']}?"):
            guid=self.power[i]["guid"];self.submit("profile",lambda:management.apply_plan(guid))
    def revert(self):
        if messagebox.askyesno("Power profile","Restore the saved previous plan?"):self.submit("profile",management.restore_plan)
    def export(self):
        name=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("JSON","*.json")])
        if name:
            try:
                with open(name,"w",encoding="utf-8") as out:json.dump({"system":self.fast,"hardware":self.slow,"fps":self.frame},out,indent=2)
                self.status.set("Telemetry exported.")
            except OSError as exc:messagebox.showerror("Export",str(exc))
    def smoke(self):
        try:
            self.fast=monitor.fast_snapshot()
            self.refresh_dashboard();self.refresh_hardware()
            for name in self.pages:
                self.select(name);self.root.update_idletasks()
            self.toggle_overlay();self.root.update_idletasks();self.toggle_overlay()
            print("ARGUS GUI smoke passed",flush=True)
            self.close()
        except Exception:
            import traceback;traceback.print_exc();os._exit(1)
    def close(self):
        self.closing=True;self.cancel_scan=True
        self.pool.shutdown(wait=False,cancel_futures=True);self.root.destroy()

def main():
    root=tk.Tk()
    App(root,smoke="--smoke" in sys.argv)
    root.mainloop()

if __name__=="__main__":main()
