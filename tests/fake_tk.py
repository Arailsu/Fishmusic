"""
Tkinter simulado: permite testar a LÓGICA da interface (abas, downloads, configurações)
em máquinas sem tela. Não testa a aparência (cores, degradês, posições).

Métodos do Tk que não importam para a lógica viram "não faz nada" (lista NO_OPS); qualquer
outro método ou atributo inexistente gera AttributeError, o que ajuda a achar erros de digitação.
"""
import itertools
import re
import sys
import types
from pathlib import Path

NO_OPS = {
    "pack_propagate", "grid_propagate", "columnconfigure", "rowconfigure", "lift", "lower",
    "tkraise", "focus_set", "focus_force", "update_idletasks", "update", "resizable", "minsize",
    "maxsize", "transient", "grab_set", "grab_release", "iconphoto", "option_add",
    "wait_visibility", "mainloop", "icursor", "see", "yview", "xview", "tag_lower", "tag_raise",
    "itemconfigure", "itemconfig", "coords",
}
_ids = itertools.count(1)


class TclError(Exception):
    pass


class Variavel:
    padrao = None

    def __init__(self, master=None, value=None, name=None):
        self._valor = self.padrao if value is None else value

    def get(self):
        return self._valor

    def set(self, valor):
        self._valor = valor


class StringVar(Variavel):
    padrao = ""


class BooleanVar(Variavel):
    padrao = False


class Misc:
    def __init__(self, master=None, cnf=None, **opcoes):
        self.master = master
        self.filhos = []
        self.opcoes = dict(cnf or {}, **opcoes)
        self.destruido = False
        self.visivel = False
        self.bindings = {}
        self.agendados = {}
        self._geo = (opcoes.get("width", 100), opcoes.get("height", 30), 0, 0)
        if master is not None and hasattr(master, "filhos"):
            master.filhos.append(self)

    def __getattr__(self, nome):
        if nome in NO_OPS:
            return lambda *a, **k: None
        raise AttributeError(f"{type(self).__name__} simulado não tem '{nome}'")

    # --- opções
    def configure(self, cnf=None, **opcoes):
        self.opcoes.update(cnf or {}, **opcoes)

    config = configure

    def cget(self, chave):
        return self.opcoes.get(chave)

    __getitem__ = cget

    def __setitem__(self, chave, valor):
        self.opcoes[chave] = valor

    # --- layout
    def pack(self, **kw):
        self.visivel = True

    def pack_forget(self):
        self.visivel = False

    def grid(self, **kw):
        self.visivel = True

    def place(self, **kw):
        self.visivel = True

    # --- eventos e agendamento
    def bind(self, sequencia, func=None, add=None):
        self.bindings.setdefault(sequencia, []).append(func)

    def disparar(self, sequencia, **evento):
        ev = types.SimpleNamespace(x=evento.pop("x", 1), y=evento.pop("y", 1),
                                   width=evento.pop("width", 300), **evento)
        for func in self.bindings.get(sequencia, []):
            func(ev)

    def after(self, ms, func=None, *args):
        ident = f"after#{next(_ids)}"
        self.agendados[ident] = (func, args)
        return ident

    def after_cancel(self, ident):
        self.agendados.pop(ident, None)

    # --- ciclo de vida
    def destroy(self):
        for filho in list(self.filhos):
            filho.destroy()
        self.destruido = True
        if self.master is not None and hasattr(self.master, "filhos") and self in self.master.filhos:
            self.master.filhos.remove(self)

    def winfo_exists(self):
        return 0 if self.destruido else 1

    # --- geometria
    def winfo_width(self):
        return self._geo[0]

    def winfo_height(self):
        return self._geo[1]

    def winfo_x(self):
        return self._geo[2]

    def winfo_y(self):
        return self._geo[3]

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080

    def clipboard_get(self):
        if Tk.area_transferencia is None:
            raise TclError("CLIPBOARD selection doesn't exist")
        return Tk.area_transferencia


class Janela(Misc):
    def __init__(self, master=None, **opcoes):
        super().__init__(master, **opcoes)
        self._titulo = ""
        self._geo_texto = ""
        self.protocolos = {}

    def title(self, texto=None):
        if texto is not None:
            self._titulo = texto
        return self._titulo

    def geometry(self, nova=None):
        if nova is not None:
            self._geo_texto = nova
            m = re.match(r"(\d+)x(\d+)(?:\+(-?\d+)\+(-?\d+))?", nova)
            if m:
                w, h = int(m[1]), int(m[2])
                x = int(m[3]) if m[3] is not None else self._geo[2]
                y = int(m[4]) if m[4] is not None else self._geo[3]
                self._geo = (w, h, x, y)
        w, h, x, y = self._geo
        return self._geo_texto or f"{w}x{h}+{x}+{y}"

    def protocol(self, nome, func=None):
        self.protocolos[nome] = func


class Tk(Janela):
    area_transferencia = None

    def __init__(self):
        super().__init__(None)
        self._geo = (200, 200, 0, 0)


class Toplevel(Janela):
    pass


class Frame(Misc):
    pass


class Label(Misc):
    pass


class Checkbutton(Misc):
    pass


class Entry(Misc):
    pass


class Scrollbar(Misc):
    def set(self, *a):
        pass


class PhotoImage(Misc):
    def __init__(self, master=None, **opcoes):
        super().__init__(master, **opcoes)
        arquivo = opcoes.get("file")
        if arquivo and not Path(arquivo).exists():
            raise TclError(f'couldn\'t open "{arquivo}"')


class Text(Misc):
    def __init__(self, master=None, **opcoes):
        super().__init__(master, **opcoes)
        self.conteudo = ""

    def insert(self, indice, texto, *tags):
        if self.opcoes.get("state") == "disabled":
            return  # igual ao Tk real: texto não é inserido em Text desabilitado
        self.conteudo += texto

    def get(self, inicio="1.0", fim="end"):
        return self.conteudo

    def delete(self, inicio, fim=None):
        self.conteudo = ""


class Canvas(Misc):
    def _novo(self, *a, **k):
        return next(_ids)

    create_rectangle = create_line = create_text = create_oval = create_polygon = _novo
    create_window = _novo

    def delete(self, *tags):
        pass


def instalar():
    """Coloca os módulos simulados no lugar do tkinter. Devolve o que havia antes."""
    antigos = {n: sys.modules.get(n) for n in
               ("tkinter", "tkinter.font", "tkinter.ttk", "tkinter.messagebox", "tkinter.filedialog")}

    tk = types.ModuleType("tkinter")
    for nome, obj in dict(TclError=TclError, StringVar=StringVar, BooleanVar=BooleanVar, Tk=Tk,
                          Toplevel=Toplevel, Frame=Frame, Label=Label, Checkbutton=Checkbutton,
                          Entry=Entry, Text=Text, Canvas=Canvas, PhotoImage=PhotoImage).items():
        setattr(tk, nome, obj)

    fonte = types.ModuleType("tkinter.font")
    fonte.families = lambda root=None: ["Segoe UI", "Consolas"]

    class Font:
        def __init__(self, root=None, **kw):
            pass

        def measure(self, texto):
            return len(texto) * 14
    fonte.Font = Font

    ttk = types.ModuleType("tkinter.ttk")

    class Style(Misc):
        def theme_use(self, nome=None):
            pass

        def configure(self, *a, **k):
            pass

        def map(self, *a, **k):
            pass

    class Combobox(Misc):
        def get(self):
            return self.opcoes["textvariable"].get()

    ttk.Style, ttk.Combobox, ttk.Scrollbar = Style, Combobox, Scrollbar

    mb = types.ModuleType("tkinter.messagebox")
    mb.chamadas, mb.resposta_askyesno = [], True

    def _registrar(nome):
        def f(titulo=None, mensagem=None, **kw):
            mb.chamadas.append((nome, titulo, mensagem))
            return "ok"
        return f
    mb.showinfo, mb.showwarning, mb.showerror = (_registrar(n) for n in ("info", "warning", "error"))

    def askyesno(titulo=None, mensagem=None, **kw):
        mb.chamadas.append(("askyesno", titulo, mensagem))
        return mb.resposta_askyesno
    mb.askyesno = askyesno

    fd = types.ModuleType("tkinter.filedialog")
    fd.retorno = ""
    fd.askdirectory = lambda **kw: fd.retorno
    fd.askopenfilename = lambda **kw: fd.retorno

    tk.font, tk.ttk, tk.messagebox, tk.filedialog = fonte, ttk, mb, fd
    sys.modules.update({"tkinter": tk, "tkinter.font": fonte, "tkinter.ttk": ttk,
                        "tkinter.messagebox": mb, "tkinter.filedialog": fd})
    return antigos


def desinstalar(antigos):
    for nome, modulo in antigos.items():
        if modulo is None:
            sys.modules.pop(nome, None)
        else:
            sys.modules[nome] = modulo
