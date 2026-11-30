// ParaFactor Board inditoja: a keret gyokereben allo exe a kozos .venv Pythonjaval inditja a core\launcher.py-t.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("ParaFactor Board")]
[assembly: AssemblyProduct("ParaFactor Board")]

static class Indito
{
    const string AppName = "ParaFactor Board";

    [STAThread]
    static int Main()
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, @".venv\Scripts\pythonw.exe");
        string launcher = Path.Combine(root, @"core\launcher.py");
        foreach (string need in new[] { python, launcher })
        {
            if (!File.Exists(need))
            {
                MessageBox.Show("Hianyzik: " + need + "\n\nAz exe a keretprogram gyokereben legyen (a .venv es a core mappa mellett).",
                    AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }
        var psi = new ProcessStartInfo(python, "\"" + launcher + "\"") { WorkingDirectory = root, UseShellExecute = false };
        try { Process.Start(psi); }
        catch (Exception e)
        {
            MessageBox.Show("Nem sikerult elinditani: " + e.Message, AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        return 0;
    }
}
