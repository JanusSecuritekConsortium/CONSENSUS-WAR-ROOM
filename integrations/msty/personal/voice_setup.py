"""Local secret entry for the existing Msty Go MCP endpoint."""
import json
import threading
import tkinter as tk
from tkinter import ttk
from urllib.parse import urlsplit
from . import store
from .msty_local import Client


DEFAULT_URL='http://127.0.0.1:6274/mcp'
CLOSE_CHECK_MS=60_000  # how often an open form checks whether the saved key works again
CLOSE_AFTER_MS=5_000   # how long the closing message stays up
WORKS_AGAIN='La conexión ya funciona: Aurelius obtuvo la clave nueva por sí solo. Esta ventana se cierra.'
SAVED='Conexión verificada y guardada. Esta ventana se cierra.'


def saved_url():
    """The endpoint saved last time, so only the new token has to be pasted after a Msty restart."""
    try:address=store.secret_read('msty-local-mcp').get('url','')
    except Exception:address=''
    return address if isinstance(address,str) and address.startswith('http://') else DEFAULT_URL


def saved_key_works(client_factory=Client):
    """True when Msty Go accepts the key saved now. Since 9.24.0 the relay fetches a new key by itself, so a
    form opened for a rejected key can become unnecessary while it is open."""
    try:client=client_factory()
    except Exception:return False  # no key saved, or an unusable address
    try:
        client.initialize();return True
    except Exception:return False
    finally:
        try:client.close()
        except Exception:pass


def close_when_working(root,token,button,state,*,works=saved_key_works,every=CLOSE_CHECK_MS,
                       start=lambda job:threading.Thread(target=job,daemon=True).start()):
    """Close the form by itself once the saved key works again (10.1.1). Before, a form opened while the
    relay fetched the key on its own stayed on the screen until the owner closed it.
    It waits while the owner is typing a key or a check is running."""
    def busy():return bool(token.get().strip()) or str(button['state'])=='disabled'
    def look():
        if busy():root.after(every,look);return
        def job():
            ok=works()
            root.after(0,lambda:finish() if ok and not busy() else root.after(every,look))
        start(job)
    def finish():
        state.set(WORKS_AGAIN);button.config(state='disabled');root.after(CLOSE_AFTER_MS,root.destroy)
    root.after(every,look)


def main():
    root=tk.Tk()
    root.title('Aurelius — conexión local para audio')
    root.geometry('650x310')
    frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Copia estos datos desde Msty Go → Settings → Tools.\nEl token se guarda cifrado en este PC; no lo envíes por chat.',wraplength=600).pack(anchor='w',pady=(0,12))
    ttk.Label(frame,text='URL del endpoint MCP local').pack(anchor='w')
    url=tk.StringVar(value=saved_url());ttk.Entry(frame,textvariable=url,width=80).pack(fill='x',pady=(0,8))
    ttk.Label(frame,text='Token de autorización (con o sin «Bearer»)').pack(anchor='w')
    token=tk.StringVar();ttk.Entry(frame,textvariable=token,show='•',width=80).pack(fill='x')
    state=tk.StringVar(value='Solo se comprueba la conexión; no se envían mensajes ni se cambia la agenda.')
    def check():
        address=url.get().strip();secret=token.get().strip()
        if secret.lower().startswith('bearer '):secret=secret[7:].strip()
        parsed=urlsplit(address)
        if parsed.scheme!='http' or parsed.hostname not in ('127.0.0.1','localhost','::1') or parsed.username or parsed.password or parsed.query or parsed.fragment or not secret:
            state.set('Introduce una URL HTTP local y su token.');return
        button.config(state='disabled');state.set('Comprobando conexión…')
        def worker():
            client=Client({'url':address,'token':secret})
            try:
                client.initialize();tools=client.tools()
                store.secret_write('msty-local-mcp',{'url':address,'token':secret})
                store.ROOT.mkdir(parents=True,exist_ok=True)
                (store.ROOT/'msty-local-tools.json').write_text(json.dumps(tools,ensure_ascii=False,indent=2),encoding='utf-8')
                root.after(0,lambda:(state.set(SAVED),root.after(CLOSE_AFTER_MS,root.destroy)))
            except Exception:
                root.after(0,lambda:state.set('No se pudo conectar. Comprueba que Msty Go está abierto y los datos son correctos.'))
            finally:
                client.close();root.after(0,lambda:button.config(state='normal'))
        threading.Thread(target=worker,daemon=True).start()
    button=ttk.Button(frame,text='Comprobar y guardar',command=check);button.pack(anchor='w',pady=14)
    ttk.Label(frame,textvariable=state,wraplength=600).pack(anchor='w')
    close_when_working(root,token,button,state)
    root.mainloop()


if __name__=='__main__':main()
