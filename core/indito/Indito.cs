// ParaFactor Board inditoja: a keret gyokereben allo exe a kozos .venv Pythonjaval inditja a core\launcher.py-t.
// Ha a .venv hianyzik (pl. frissen letoltott release) vagy a core\requirements.txt valtozott, elobb a core\setup.ps1 fut.
// Adatmappa (.venv, plugins, beallitasok): telepitve (van "installed" jelzofajl) %LOCALAPPDATA%\ParaFactor Board,
// kulonben a sajat mappaja; a core\plugins.py data_root() ugyanigy dont.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("ParaFactor Board")]
[assembly: AssemblyProduct("ParaFactor Board")]

static class Indito
{
    const string AppName = "ParaFactor Board";
    static readonly string[] Languages = { "hu", "en", "de", "fr", "es", "it", "pl" };
    static string AppRoot;
    static string Lang = "hu";

    [STAThread]
    static int Main()
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string data = DataRoot(root);
        AppRoot = root;
        Lang = LangCode(root, data);
        string python = Path.Combine(data, @".venv\Scripts\pythonw.exe");
        string launcher = Path.Combine(root, @"core\launcher.py");
        string setup = Path.Combine(root, @"core\setup.ps1");
        foreach (string need in new[] { launcher, setup })
        {
            if (!File.Exists(need))
            {
                MessageBox.Show(F("Hiányzik: {path}\n\nAz exe a keretprogram gyökerében legyen (a core mappa mellett).", "path", need),
                    AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }

        if (!File.Exists(python))
        {
            var answer = MessageBox.Show(T("Első indítás: ebben a mappában még nincs telepítve a futtatókörnyezet (Python 3.12 és a szükséges csomagok).\n\nTelepítsem most? Internetkapcsolat kell, pár percig tart."),
                AppName, MessageBoxButtons.YesNo, MessageBoxIcon.Question);
            if (answer != DialogResult.Yes) return 1;
        }
        if (NeedsSetup(root, data, python))
        {
            if (!RunSetup(root, data, setup) || NeedsSetup(root, data, python))
            {
                MessageBox.Show(T("A futtatókörnyezet telepítése nem sikerült.\n\nKézzel: powershell -ExecutionPolicy Bypass -File core\\setup.ps1"),
                    AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }

        var psi = new ProcessStartInfo(python, "\"" + launcher + "\"") { WorkingDirectory = root, UseShellExecute = false };
        try { Process.Start(psi); }
        catch (Exception e)
        {
            MessageBox.Show(F("Nem sikerült elindítani: {error}", "error", e.Message), AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        return 0;
    }

    static string DataRoot(string root)
    {
        if (!File.Exists(Path.Combine(root, "installed"))) return root;
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), AppName);
    }

    static bool NeedsSetup(string root, string data, string python)
    {
        if (!File.Exists(python)) return true;
        string requirements = Path.Combine(root, @"core\requirements.txt");
        string stamp = Path.Combine(data, @".venv\board-requirements.txt");
        if (!File.Exists(requirements)) return false;
        return !File.Exists(stamp) || File.ReadAllText(stamp) != File.ReadAllText(requirements);
    }

    static bool RunSetup(string root, string data, string setup)
    {
        string args = "-NoProfile -ExecutionPolicy Bypass -File \"" + setup + "\" -DataDir \"" + data.TrimEnd('\\') + "\"";
        var psi = new ProcessStartInfo("powershell.exe", args) { WorkingDirectory = root, UseShellExecute = false };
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
            MessageBox.Show(F("Nem sikerült elindítani a telepítőt: {error}", "error", e.Message), AppName, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return false;
        }
    }

    // The same strings as core/lang/<code>.json (Hungarian is the key). The exe has no JSON library.
    static string LangCode(string root, string data)
    {
        foreach (string cfg in new[] { Path.Combine(data, "config.json"), Path.Combine(root, @"core\config.json") })
        {
            string code = ReadJsonString(cfg, "language");
            if (code != null && Array.IndexOf(Languages, code) >= 0) return code;
        }
        return "hu";
    }

    static string T(string key)
    {
        if (Lang == "hu") return key;
        string value = ReadJsonString(Path.Combine(AppRoot, @"core\lang", Lang + ".json"), key);
        return string.IsNullOrEmpty(value) ? key : value;
    }

    static string F(string key, string name, string value)
    {
        return T(key).Replace("{" + name + "}", value);
    }

    static string ReadJsonString(string path, string key)
    {
        if (!File.Exists(path)) return null;
        string json;
        try { json = File.ReadAllText(path, Encoding.UTF8); }
        catch (IOException) { return null; }
        string needle = "\"" + EscapeJson(key) + "\"";
        int i = 0;
        while ((i = json.IndexOf(needle, i, StringComparison.Ordinal)) >= 0)
        {
            int after = i + needle.Length;
            int colon = json.IndexOf(':', after);
            if (colon < 0) return null;
            if (json.Substring(after, colon - after).Trim().Length != 0) { i = after; continue; }
            int q = json.IndexOf('"', colon + 1);
            if (q < 0) return null;
            return UnescapeJson(json, q + 1);
        }
        return null;
    }

    static string EscapeJson(string text)
    {
        var sb = new StringBuilder();
        foreach (char c in text)
        {
            if (c == '\\' || c == '"') sb.Append('\\').Append(c);
            else if (c == '\n') sb.Append("\\n");
            else if (c == '\r') sb.Append("\\r");
            else sb.Append(c);
        }
        return sb.ToString();
    }

    static string UnescapeJson(string json, int start)
    {
        var sb = new StringBuilder();
        for (int p = start; p < json.Length; p++)
        {
            char c = json[p];
            if (c == '\\' && p + 1 < json.Length)
            {
                char n = json[++p];
                if (n == 'n') sb.Append('\n');
                else if (n == 'r') sb.Append('\r');
                else if (n == 't') sb.Append('\t');
                else sb.Append(n);
                continue;
            }
            if (c == '"') return sb.ToString();
            sb.Append(c);
        }
        return null;
    }
}
