"""Bounded shutdown of this executable only. Never enumerate/kill other processes."""
import os
import sys
import threading


class ExitGuard:
    def __init__(self,enabled=False,exit_fn=os._exit,timeout=6):
        self.enabled=enabled
        self.exit_fn=exit_fn
        self.timeout=timeout
        self.done=threading.Event()
        self.thread=None

    def arm(self):
        if not self.enabled or self.thread is not None: return
        def watch():
            if not self.done.wait(self.timeout):
                self.exit_fn(0)
        self.thread=threading.Thread(target=watch,name='h1r0-exit-guard',daemon=True)
        self.thread.start()

    def finish(self,code=0):
        # Qt has left its event loop; background workers were already stopped.
        # _exit avoids hanging in COM/Python finalizers in the frozen child.
        # PyInstaller's parent then cleans its extraction directory and exits.
        if self.enabled:
            self.exit_fn(int(code))
        self.done.set()


exit_guard=ExitGuard(enabled=bool(getattr(sys,'frozen',False)))
