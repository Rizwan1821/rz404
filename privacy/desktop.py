"""Read-only local desktop reader. Mutations use the explicit owner CLI."""
def show(report):
    import tkinter as tk
    from tkinter import ttk
    app=tk.Tk();app.title("RZ404 · Privacy review");app.geometry("760x590");app.minsize(340,420);app.configure(bg="#191919")
    head=tk.Frame(app,bg="#191919");head.pack(fill="x",padx=20,pady=14)
    tk.Label(head,text="RZ404",fg="#f1efeb",bg="#191919",font=("Helvetica",19,"bold")).pack(side="left")
    tk.Label(head,text=report["mode"],fg="#edc2c3",bg="#191919",font=("Helvetica",10)).pack(side="right")
    body=tk.Frame(app,bg="#f1efeb");body.pack(fill="both",expand=True,padx=8,pady=(0,8))
    tk.Label(body,text="Privacy review",font=("Helvetica",22,"bold"),fg="#191919",bg="#f1efeb").pack(anchor="w",padx=16,pady=(12,3))
    profiles=list(report["profiles"])
    def panel(_=None):
        text.configure(state="normal");text.delete("1.0","end")
        if selected.get()=="Breach notices":
            for n in report["notices"]:
                text.insert("end",n["incident"]+"\n","heading");text.insert("end",n["state"]+" · "+n["source"]+"\n")
                if n["classes"]:text.insert("end",", ".join(n["classes"])+"\n"+report["attribution"]+"\n")
            if not report["notices"]:text.insert("end","No owner-reported notices.")
        else:
            events=report["profiles"].get(selected.get(),[])
            for event in reversed(events):
                text.insert("end","Review "+str(event["id"])+"\n","heading")
                for k,found in event["signals"].items():
                    label="Present" if found else "Cleared in this excerpt" if k in event["cleared"] else "Absent from excerpt"
                    text.insert("end",k.capitalize()+" · "+label+"\n")
                    if found:text.insert("end",report["actions"][k]+"\n","note")
                text.insert("end","\n")
        text.insert("end","\n"+report["scope"],"note");text.configure(state="disabled")
    selected=tk.StringVar(value=(profiles+["Breach notices"])[0])
    chooser=ttk.Combobox(body,textvariable=selected,values=profiles+["Breach notices"],state="readonly");chooser.pack(fill="x",padx=16,pady=9);chooser.bind("<<ComboboxSelected>>",panel)
    area=tk.Frame(body);area.pack(fill="both",expand=True,padx=16,pady=(0,14))
    text=tk.Text(area,wrap="word",font=("Helvetica",12),padx=12,pady=8,fg="#191919",bg="white",relief="flat")
    scroll=ttk.Scrollbar(area,command=text.yview);text.configure(yscrollcommand=scroll.set);scroll.pack(side="right",fill="y");text.pack(fill="both",expand=True)
    text.tag_config("heading",font=("Helvetica",14,"bold"),foreground="#95343c",spacing1=5);text.tag_config("note",foreground="#514848")
    panel();app.mainloop()
