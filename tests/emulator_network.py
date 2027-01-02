"""Bounded readiness for the disposable API35 emulator; not application trust."""
import re,subprocess,time

# Exactly the three public hostnames already allowed by ReleasePolicy.
# A TCP connection carries no credentials or application payload. It is not
# a TLS, HTTP, release identity, signature or update eligibility assertion.
HOSTS=('api.github.com','github.com','release-assets.githubusercontent.com')

def default_state(dump):
    matches=re.findall(r'^\s*Active default network:\s*(none|[0-9]+)\s*$',dump,re.M|re.I)
    if len(matches)!=1:raise ValueError('Ambiguous disposable default network')
    identifier=matches[0].casefold()
    if identifier=='none':return None,'offline'
    # Current Networks is a list of NetworkAgentInfo.toString() values.
    # Match the exact current net ID, not other agents or request history.
    lines=re.findall(r'^\s*NetworkAgentInfo\{network\{'+re.escape(identifier)+r'\}[^\r\n]*$',dump,re.M)
    if len(lines)!=1 or lines[0].count(' nc{')!=1:return identifier,'unknown'
    caps=re.findall(r'\bCapabilities:\s*([A-Z0-9_]+(?:&[A-Z0-9_]+)*)',lines[0].split(' nc{',1)[-1])
    if len(caps)!=1:return identifier,'unknown'
    values=set(caps[0].split('&'))
    return identifier,('validated' if {'INTERNET','VALIDATED'}<=values else 'unvalidated')

def network_state(adb,timeout=10):
    return default_state(adb('shell','dumpsys','connectivity',timeout=timeout))

def tcp_probe(adb,timeout=6):
    # API35 toybox nc -z uses zero I/O and -w bounds connection establishment.
    # No probing of arbitrary hosts or ports. The real application must still
    # fetch authenticated HTTPS metadata/digests and verify the signed APK.
    for host in HOSTS:
        try:adb('shell','toybox','nc','-z','-w','4',host,'443',timeout=timeout)
        except (subprocess.SubprocessError,OSError):return False
    return True

def wait_online(adb,seconds=45,clock=time.monotonic,sleep=time.sleep):
    deadline=clock()+seconds
    last='unknown';reachable=False
    while clock()<deadline:
        try:
            identifier,last=network_state(adb,timeout=max(.1,min(5,deadline-clock())))
            reachable=False
            if last=='validated':
                # Bound the entire probe sequence, not merely each socket.
                def bounded(*args,timeout):
                    remaining=deadline-clock()
                    if remaining<=0:raise subprocess.TimeoutExpired('readiness',seconds)
                    return adb(*args,timeout=min(timeout,remaining))
                reachable=tcp_probe(bounded)
                if reachable:
                    # A route can change during a probe. Recheck exact
                    # validated default state before declaring readiness.
                    confirmed,last=network_state(adb,timeout=max(.1,min(5,deadline-clock())))
                    if confirmed==identifier and last=='validated' and clock()<deadline:
                        print('Disposable network validated; fixed public GitHub endpoints TCP reachable',flush=True)
                        return
                    if confirmed!=identifier:last='default route changed'
        except (subprocess.SubprocessError,OSError,ValueError):last='unknown'
        sleep(min(.5,max(0,deadline-clock())))
    raise AssertionError('Disposable emulator online readiness failed; default='+last+', fixed endpoints reachable='+str(reachable))
