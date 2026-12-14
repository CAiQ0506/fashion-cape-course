"""Run the local dashboard without depending on a terminal window staying open."""
from pathlib import Path
import argparse,logging,os,sys,threading,time,urllib.request,json,webbrowser

ROOT=Path(__file__).resolve().parents[1]
ADDRESS='http://127.0.0.1:7860'

def ready():
    try:
        with urllib.request.urlopen(ADDRESS+'/api/health',timeout=1) as response:
            return json.load(response).get('service')=='fashion-parsing'
    except (OSError,ValueError):return False

def open_when_ready():
    for _ in range(120):
        if ready():
            webbrowser.open(ADDRESS)
            return
        time.sleep(.5)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--open',action='store_true',help='Open the browser once the service is ready')
    options=parser.parse_args()
    if ready():
        if options.open:webbrowser.open(ADDRESS)
        return
    os.chdir(ROOT);sys.path.insert(0,str(ROOT))
    logs=ROOT/'results/logs';logs.mkdir(parents=True,exist_ok=True)
    output=(logs/'visualization.log').open('a',encoding='utf-8',buffering=1)
    sys.stdout=output;sys.stderr=output
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s',stream=output,force=True)
    # The lock is released by Windows even if this process exits unexpectedly.
    import msvcrt
    instance=(logs/'visualization.lock').open('a+b')
    instance.seek(0,2)
    if instance.tell()==0:instance.write(b'0');instance.flush()
    instance.seek(0)
    try:msvcrt.locking(instance.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        if options.open:open_when_ready()
        return
    if options.open:threading.Thread(target=open_when_ready,daemon=True).start()
    try:
        import uvicorn
        logging.info('Starting dashboard, PID=%s, project=%s',os.getpid(),ROOT)
        uvicorn.run('app:app',host='127.0.0.1',port=7860,log_config=None)
    except BaseException:
        logging.exception('Dashboard stopped unexpectedly')
        raise
    finally:
        logging.info('Dashboard stopped, PID=%s',os.getpid())
        instance.close()

if __name__=='__main__':main()
