// ParaFactor Board inditoja: a keret gyokereben allo exe a kozos .venv Pythonjaval inditja a core\launcher.py-t.
// Ha a .venv hianyzik (pl. frissen letoltott release) vagy a core\requirements.txt valtozott, elobb a core\setup.ps1 fut.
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
        string setup = Path.Combine(root, @"core\setup.ps1");
        foreach (string need in new[] { launcher, setup })
        {
            if (!File.Exists(need))
            {
                MessageBox.Show("Hianyzik: " + need + "\n\nAz exe a keretprogram gyokereben legyen (a core mappa mellett).",
                    AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }

        if (!File.Exists(python))
        {
            var answer = MessageBox.Show("Elso inditas: ebben a mappaban meg nincs telepitve a futtatokornyezet " +
                "(Python 3.12 es a szukseges csomagok).\n\nTelepitsem most? Internetkapcsolat kell, par percig tart.",
                AppName, MessageBoxButtons.YesNo, MessageBoxIcon.Question);
            if (answer != DialogResult.Yes) return 1;
        }
        if (NeedsSetup(root, python))
        {
            if (!RunSetup(root, setup) || NeedsSetup(root, python))
            {
                MessageBox.Show("A futtatokornyezet telepitese nem sikerult.\n\nKezzel: powershell -ExecutionPolicy Bypass -File core\\setup.ps1",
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

    static bool NeedsSetup(string root, string python)
    {
        if (!File.Exists(python)) return true;
        string requirements = Path.Combine(root, @"core\requirements.txt");
        string stamp = Path.Combine(root, @".venv\board-requirements.txt");
        if (!File.Exists(requirements)) return false;
        return !File.Exists(stamp) || File.ReadAllText(stamp) != File.ReadAllText(requirements);
    }

    static bool RunSetup(string root, string setup)
    {
        var psi = new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -File \"" + setup + "\"")
            { WorkingDirectory = root, UseShellExecute = false };
        try
        {
            using (var p = Process.Start(psi))
            {
                p.WaitForExit();
                return p.ExitCode == 0;
            }
        }
        catch (Exception e)
        {
            MessageBox.Show("Nem sikerult elinditani a telepitot: " + e.Message, AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return false;
        }
    }
}
