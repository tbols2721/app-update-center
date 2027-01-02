#!/usr/bin/env python3
import subprocess,unittest
from emulator_network import default_state,wait_online,HOSTS

def dump(default='100',caps='INTERNET&VALIDATED',extra=''):
    return ('Active default network: '+default+'\nCurrent Networks:\n'
            '  NetworkAgentInfo{network{100} handle{1} ni{WIFI} lp{redacted} nc{[ Transports: WIFI Capabilities: '+caps+' LinkUpBandwidth>=1Kbps]}}\n'+extra)

class ReadinessTest(unittest.TestCase):
    def test_exact_default_validation(self):
        self.assertEqual(default_state(dump()),('100','validated'))
        self.assertEqual(default_state(dump('none')),(None,'offline'))
        self.assertEqual(default_state(dump(caps='INTERNET&NOT_VALIDATED')),('100','unvalidated'))
        self.assertEqual(default_state(dump('101')),('101','unknown'))
        self.assertEqual(default_state(dump(caps='INTERNET',extra='NetworkAgentInfo{network{101} nc{[ Transports: WIFI Capabilities: INTERNET&VALIDATED]}}\n')),('100','unvalidated'))
        self.assertEqual(default_state(dump(caps='VALIDATED')),('100','unvalidated'))
        self.assertEqual(default_state(dump().replace(' nc{',' other{')),('100','unknown'))
        self.assertEqual(default_state(dump(extra='NetworkAgentInfo{network{100} nc{[ Capabilities: INTERNET&VALIDATED]}}\n')),('100','unknown'))
        with self.assertRaises(ValueError): default_state(dump()+'Active default network: 101\n')
    def test_wait_for_validated_and_fixed_endpoints(self):
        elapsed=[0.0];calls=[];states=iter([dump(caps='INTERNET'),dump(),dump()])
        def adb(*args,timeout):
            self.assertGreater(timeout,0);calls.append(args)
            if args==('shell','dumpsys','connectivity'):return next(states)
            self.assertEqual(args[:5],('shell','toybox','nc','-z','-w'))
            self.assertEqual(args[-1],'443')
            return ''
        wait_online(adb,3,clock=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
        self.assertEqual([args[-2] for args in calls if args[1]=='toybox'],list(HOSTS))
    def test_different_validated_default_id_never_passes(self):
        elapsed=[0.0];checks=[0]
        def adb(*args,timeout):
            if args==('shell','dumpsys','connectivity'):
                checks[0]+=1
                return dump() if checks[0]%2 else dump().replace('100','101')
            return ''
        with self.assertRaisesRegex(AssertionError,'default route changed') as error:
            wait_online(adb,2,clock=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
        self.assertNotIn('100',str(error.exception));self.assertNotIn('101',str(error.exception))
    def test_unreachable_and_route_change_never_pass(self):
        for route_change in (False,True):
            elapsed=[0.0];checks=[0]
            def adb(*args,timeout):
                if args==('shell','dumpsys','connectivity'):
                    checks[0]+=1
                    return dump(caps='INTERNET') if route_change and checks[0]%2==0 else dump()
                if not route_change:raise subprocess.CalledProcessError(1,args)
                return ''
            with self.assertRaisesRegex(AssertionError,'readiness failed'):
                wait_online(adb,2,clock=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
if __name__=='__main__':unittest.main()
