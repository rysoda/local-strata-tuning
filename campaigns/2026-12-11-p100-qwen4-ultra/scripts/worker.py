"""Run the queue and publish only on a validated completion."""
import ctypes
from ctypes import wintypes
import importlib
import sys
import run
import finish


def handoff(pid, token):
    """Wait for a specific predecessor; never stop it or clear another pause."""
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    api.OpenProcess.restype=wintypes.HANDLE
    api.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    api.WaitForSingleObject.restype=wintypes.DWORD
    api.CloseHandle.argtypes=[wintypes.HANDLE]
    h=api.OpenProcess(0x00100000,False,int(pid))
    if not h: raise OSError(ctypes.get_last_error(),'Could not obtain predecessor wait handle')
    try:
        print('Waiting for current benchmark to checkpoint before resuming the upgraded supervisor.',flush=True)
        status=api.WaitForSingleObject(h,3*3600*1000)
        if status != 0: raise RuntimeError(f'Predecessor wait failed: {status}')
    finally: api.CloseHandle(h)
    state=run.bm.load(run.STATE)
    if state['phase']!='paused' or state.get('current') or state.get('supervisor_pid')!=int(pid) or not run.STOP.is_file() or run.STOP.read_text().strip()!=token:
        raise RuntimeError('No verified clean handoff; retaining current state and pause flag')
    run.STOP.unlink()


if __name__ == '__main__':
    if len(sys.argv)>1:
        if len(sys.argv)!=4 or sys.argv[1]!='--handoff': raise SystemExit('usage: worker.py [--handoff PID TOKEN]')
        handoff(*sys.argv[2:])
        importlib.reload(run)
        importlib.reload(finish)
    sys.argv[1:] = ['--run']
    run.main()
    state = run.bm.load(run.STATE)
    if state['phase'] == 'complete':
        try:
            finish.publish()
        except Exception as e:
            state['publish_error'] = str(e)
            run.checkpoint(state)
            finish.report(state)
            raise
