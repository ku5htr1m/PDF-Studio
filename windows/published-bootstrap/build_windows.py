"""Build a transparent tiny Windows x64 launcher with GNU as/ld and an embedded
ZIP. No third party binaries, networking, packers or obfuscation.
The launcher only sets its path in the child environment and invokes the
included PowerShell installer. The installer payload is appended as a ZIP."""
import pathlib, struct, subprocess, tempfile, zipfile, io, hashlib, sys
P=pathlib.Path(__file__).resolve().parent
OUT=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else P/"dist")
OUT.mkdir(parents=True,exist_ok=True)
def align(n,m): return (n+m-1)//m*m
def utf16(s):return s.encode("utf-16-le")+b"\x00\x00"
# The short command extracts the ZIP appended to the executable. Source
# remains readable in the archive and in the separately distributed ZIP.
ps = """$ErrorActionPreference='Stop'; $t=Join-Path ([IO.Path]::GetTempPath()) ('PDFStudioSetup-'+[Guid]::NewGuid().ToString('N')); try { New-Item -ItemType Directory -Path $t | Out-Null; $b=[IO.File]::ReadAllBytes($env:PDFSTUDIO_SETUP_EXE); $n=[BitConverter]::ToUInt64($b,$b.Length-8); if($n -lt 100 -or $n -gt ($b.Length-8)){throw 'Invalid embedded payload.'}; $z=Join-Path $t 'bundle.zip'; $f=[IO.File]::Create($z); try {$f.Write($b,[int]($b.Length-8-$n),[int]$n)} finally {$f.Dispose()}; Expand-Archive -LiteralPath $z -DestinationPath $t -Force; $env:PDFSTUDIO_SETUP_DIR=$t; Remove-Item Env:PDFSTUDIO_SETUP_EXE; & ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $t 'setup.ps1')))) } catch { Write-Host $_.Exception.Message; Add-Type -AssemblyName System.Windows.Forms; [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message,'PDF Studio Setup'); exit 1 } finally { if(Test-Path $t){Remove-Item -LiteralPath $t -Recurse -Force -ErrorAction SilentlyContinue} }"""
command='powershell.exe -NoLogo -NoProfile -Command "& {'+ps+'}"'
imports=[("KERNEL32.dll",["GetModuleFileNameW","SetEnvironmentVariableW","GetSystemDirectoryW","CreateProcessW","WaitForSingleObject","GetExitCodeProcess","CloseHandle","ExitProcess"]),("USER32.dll",["MessageBoxW"])]
asm=r"""
.text
.global start
start:
    sub $104, %rsp
    xor %ecx,%ecx
    lea pathbuf(%rip),%rdx
    mov $32768,%r8d
    call *IAT_GetModuleFileNameW(%rip)
    test %eax,%eax
    jz failed
    cmp $32768,%eax
    jae failed
    lea varname(%rip),%rcx
    lea pathbuf(%rip),%rdx
    call *IAT_SetEnvironmentVariableW(%rip)
    test %eax,%eax
    jz failed
    lea ps_path(%rip),%rcx
    mov $32768,%edx
    call *IAT_GetSystemDirectoryW(%rip)
    test %eax,%eax
    jz failed
    cmp $32700,%eax
    jae failed
    lea ps_path(%rip),%rdi
    lea (%rdi,%rax,2),%rdi
    lea ps_suffix(%rip),%rsi
    mov $39,%ecx
    rep movsw
    lea ps_path(%rip),%rcx
    lea cmdline(%rip),%rdx
    xor %r8d,%r8d
    xor %r9d,%r9d
    movq $0,32(%rsp)
    movq $0,40(%rsp)
    movq $0,48(%rsp)
    movq $0,56(%rsp)
    lea si(%rip),%rax
    mov %rax,64(%rsp)
    lea pi(%rip),%rax
    mov %rax,72(%rsp)
    call *IAT_CreateProcessW(%rip)
    test %eax,%eax
    jz failed
    mov pi(%rip),%rcx
    mov $-1,%edx
    call *IAT_WaitForSingleObject(%rip)
    mov pi(%rip),%rcx
    lea result(%rip),%rdx
    call *IAT_GetExitCodeProcess(%rip)
    mov pi(%rip),%rcx
    call *IAT_CloseHandle(%rip)
    mov pi+8(%rip),%rcx
    call *IAT_CloseHandle(%rip)
    mov result(%rip),%ecx
    call *IAT_ExitProcess(%rip)
failed:
    xor %ecx,%ecx
    lea errmsg(%rip),%rdx
    lea title(%rip),%r8
    mov $16,%r9d
    call *IAT_MessageBoxW(%rip)
    mov $1,%ecx
    call *IAT_ExitProcess(%rip)
    int3
.data
data_start:
"""
for i,(lib,names) in enumerate(imports):
    asm+=f".long ILT_{i}-data_start+0x2000,0,0,DLL_{i}-data_start+0x2000,IAT_{i}-data_start+0x2000\n"
asm+=".zero 20\n.balign 8\n"
for i,(lib,names) in enumerate(imports):
    asm+=f"ILT_{i}:\n"
    for name in names:asm+=f".quad H_{name}-data_start+0x2000\n"
    asm+=".quad 0\n"
for i,(lib,names) in enumerate(imports):
    asm+=f"IAT_{i}:\n"
    for name in names:asm+=f"IAT_{name}: .quad H_{name}-data_start+0x2000\n"
    asm+=".quad 0\n"
for i,(lib,names) in enumerate(imports):
    asm+=f'DLL_{i}: .asciz "{lib}"\n'
    for name in names:asm+=f'.balign 2\nH_{name}: .short 0\n.asciz "{name}"\n'
for label,value in [("varname","PDFSTUDIO_SETUP_EXE"),("cmdline",command),("errmsg","Windows could not start PowerShell. Use the fallback ZIP or contact support."),("title","PDF Studio Setup"),("ps_suffix",r"\WindowsPowerShell\v1.0\powershell.exe")]:
    asm+=f".balign 2\n{label}: .byte "+",".join(map(str,utf16(value)))+"\n"
asm+=".balign 8\nsi: .long 104\n.zero 100\npi: .zero 24\nresult: .long 1\n.balign 2\npathbuf: .zero 65536\nps_path: .zero 65536\n"
with tempfile.TemporaryDirectory() as t:
    d=pathlib.Path(t)
    (d/"start.s").write_text(asm)
    subprocess.run(["as","--64",str(d/"start.s"),"-o",str(d/"start.o")],check=True)
    subprocess.run(["ld","-Ttext=0x1000","-Tdata=0x2000","-e","start",str(d/"start.o"),"-o",str(d/"start.elf")],check=True)
    for sec in ["text","data"]:
        subprocess.run(["objcopy","-j","."+sec,"-O","binary",str(d/"start.elf"),str(d/sec)],check=True)
    text=(d/"text").read_bytes();data=(d/"data").read_bytes()
# PE32+ header. Native x86-64 code uses exclusively RIP-relative addresses.
# Standard imports are in .data; .text is read/execute, .data read/write.
assert len(text)<=0x1000
pe=bytearray(512)
pe[:2]=b"MZ";struct.pack_into("<I",pe,0x3c,0x80)
pe[0x80:0x84]=b"PE\0\0"
struct.pack_into("<HHIIIHH",pe,0x84,0x8664,2,0,0,0,240,0x23)
o=0x98
struct.pack_into("<HBBIIIIIQII",pe,o,0x20b,1,0,align(len(text),512),align(len(data),512),0,0x1000,0x1000,0x140000000,4096,512)
struct.pack_into("<HHHHHHIIIIHHQQQQII",pe,o+40,6,0,1,0,6,0,0,align(0x2000+len(data),4096),512,0,3,0x8100,0x100000,0x1000,0x100000,0x1000,0,16)
# import table is data start, three descriptors including terminator
struct.pack_into("<II",pe,o+112+8,0x2000,60)
def section(off,name,raw,va,ptr,flags):
    struct.pack_into("<8sIIIIIIHHI",pe,off,name,len(raw),va,align(len(raw),512),ptr,0,0,0,0,flags)
section(o+240,b".text",text,0x1000,512,0x60000020)
section(o+280,b".data",data,0x2000,512+align(len(text),512),0xC0000040)
def padded(b):return b+b"\0"*(align(len(b),512)-len(b))
def archive(target,source=False):
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in ["setup.ps1","Install.cmd"]:
            z.write(P/name,name)
        for f in (P/"payload").rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix!=".pyc":
                z.write(f,f.relative_to(P))
        if source:z.write(P/"build_windows.py","build_windows.py")
buf=io.BytesIO();archive(buf);payload=buf.getvalue()
exe=OUT/"PDF-Studio-Windows-x64-Setup.exe"
exe.write_bytes(pe+padded(text)+padded(data)+payload+struct.pack("<Q",len(payload)))
archive(OUT/"PDF-Studio-Windows-Source.zip",True)
archive(OUT/"PDF-Studio-Windows-Installer.zip")
for f in [exe,OUT/"PDF-Studio-Windows-Source.zip",OUT/"PDF-Studio-Windows-Installer.zip"]:
    print(f.name,f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest())
# Verify the payload extracted from the actual EXE.
b=exe.read_bytes();n=struct.unpack("<Q",b[-8:])[0]
with zipfile.ZipFile(io.BytesIO(b[-8-n:-8])) as z:
    assert z.testzip() is None and "payload/pdfstudio/app.py" in z.namelist()
