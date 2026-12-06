from tkinter import ttk


class PreviewPages:
    size = 50

    def __init__(self, parent, render):
        self.render = render
        self.bar = ttk.Frame(parent)
        self.prev = ttk.Button(self.bar, text="Anterior", command=lambda:self.show(self.page-1))
        self.prev.pack(side="left")
        self.caption = ttk.Label(self.bar)
        self.caption.pack(side="left")
        self.next = ttk.Button(self.bar, text="Siguiente", command=lambda:self.show(self.page+1))
        self.next.pack(side="left")

    def reset(self, groups, summary=""):
        self.groups = tuple(groups)
        self.total = sum(len(items) for _,items in self.groups)
        self.summary = summary
        self.bar.pack_forget()
        if self.total > self.size:
            self.bar.pack(anchor="w")
        self.show(0)

    def show(self, page):
        self.page = page
        offset = page*self.size
        paths = []
        for folder, items in self.groups:
            if offset >= len(items):
                offset -= len(items)
                continue
            paths.extend(str(folder/i.name) for i in items[offset:offset+self.size-len(paths)])
            offset = 0
            if len(paths) == self.size:
                break
        pages = max(1,(self.total+self.size-1)//self.size)
        self.prev.state(["disabled"] if page == 0 else ["!disabled"])
        self.next.state(["disabled"] if page+1 >= pages else ["!disabled"])
        self.caption.configure(text=f"{page+1} / {pages}")
        self.render("\n".join(filter(None,[self.summary,*paths])))
