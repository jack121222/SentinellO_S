from core.scans.profiles import ScanProfile


NMAP_ARGUMENTS = {
    ScanProfile.QUICK: "-T4 -F",
    ScanProfile.HOST: "-sn",
    ScanProfile.PORT: "-sT",
    ScanProfile.SERVICE: "-sV",
    ScanProfile.OS: "-O",
    ScanProfile.AGGRESSIVE: "-A",
    ScanProfile.VULNERABILITY: "-sV --script vuln",
    ScanProfile.FULL: "-A -T4"
}
