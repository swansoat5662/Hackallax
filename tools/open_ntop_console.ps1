# Open nTop's Python Console when no key can be typed into its window (for example while the Windows desktop is
# locked): the Ctrl+` that opens the panel is posted to nTop's own window as messages. Nothing else is touched.
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools/open_ntop_console.ps1
function Listening { [bool](Get-NetTCPConnection -LocalPort 2222 -State Listen -ErrorAction SilentlyContinue) }
if (Listening) { "console already listening"; exit 0 }
$p = Get-Process -Name ntop -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { "no nTop window"; exit 1 }
Add-Type @"
using System; using System.Runtime.InteropServices;
public class Post {
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool attach);
  [DllImport("user32.dll")] public static extern bool GetKeyboardState(byte[] s);
  [DllImport("user32.dll")] public static extern bool SetKeyboardState(byte[] s);
  [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint code, uint type);
  public static string CtrlBacktick(IntPtr h) {
    uint pid; uint target = GetWindowThreadProcessId(h, out pid); uint me = GetCurrentThreadId();
    bool attached = AttachThreadInput(me, target, true);
    PostMessage(h, 0x0007, IntPtr.Zero, IntPtr.Zero);                 // WM_SETFOCUS: the window takes itself as the active one
    System.Threading.Thread.Sleep(400);
    byte[] s = new byte[256]; GetKeyboardState(s);
    s[0x11] |= 0x80; s[0xA2] |= 0x80; SetKeyboardState(s);            // Ctrl held, as far as this window's thread can tell
    uint scan = MapVirtualKey(0xC0, 0);
    PostMessage(h, 0x0100, (IntPtr)0xC0, (IntPtr)(1 | (scan << 16)));                    // WM_KEYDOWN, the ` key
    System.Threading.Thread.Sleep(150);
    PostMessage(h, 0x0101, (IntPtr)0xC0, (IntPtr)(1 | (scan << 16) | 0xC0000000));       // WM_KEYUP
    System.Threading.Thread.Sleep(500);
    GetKeyboardState(s); s[0x11] &= 0x7F; s[0xA2] &= 0x7F; SetKeyboardState(s);
    AttachThreadInput(me, target, false);
    return "attached " + attached + ", scan code " + scan;
  }
}
"@
"posting Ctrl+backtick to '" + $p.MainWindowTitle + "': " + [Post]::CtrlBacktick($p.MainWindowHandle)
for ($n = 0; $n -lt 10; $n++) { Start-Sleep -Seconds 2; if (Listening) { "console listening after $(($n + 1) * 2) s"; exit 0 } }
"console port still closed"
exit 2
