// Alanbix Pilote (Windows): the relay that lets the PCs of the LAN share game archives. Alanbix puts this file
// inside the script it hands out; the script compiles it with Add-Type (Windows PowerShell 5.1: C# 5 only).
//
// Launcher side, on 127.0.0.1, only while Alanbix Pilote installs games (the launcher's server address points
// here meanwhile): everything goes to the LAN's LANCommander server, but a game's download. For that one, Alanbix
// says where to take the archive from: another PC of the LAN that keeps a copy, else the server. The archive goes
// to the launcher as it comes, hashed on the way; from a PC, its last mega-byte waits until the hash is Alanbix's
// one, so a damaged or altered copy makes the install fail and the launcher tries again (Alanbix then names
// another source). With sharing ticked, a copy stays in the games disk's sharing folder for the others; copies
// are the first thing to go when that disk runs short.
//
// LAN side, while sharing is ticked and the window is open: serves the copies, each only to whoever shows a
// ticket Alanbix handed out for it.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;

namespace AlanbixPilote
{
    public static class Relay
    {
        public const int SharePort = 47200;
        const int Hold = 1 << 20;
        const long Margin = 1L << 30;   // room left on the disk beside a game and its copy
        const int CopyShare = 10;       // and a new copy is kept only with a tenth of the disk still free (Margin at least)
        static readonly Regex Download = new Regex(@"^/api/Games/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})/Download$");
        static readonly Regex Archive = new Regex(@"^/archives/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$");
        static readonly JavaScriptSerializer Json = new JavaScriptSerializer();
        static readonly object Gate = new object();
        static readonly object StateGate = new object();   // one report to Alanbix at a time

        static string server, alanbix, token, cache;
        static HttpListener launcher;
        static TcpListener peers;
        public static int Port;            // the launcher side's port, while it runs
        public static bool Keep;           // sharing ticked: keep a copy of each game for the LAN
        public static string ShareUrl;     // where this PC serves its copies, null when it does not
        public static string Current = ""; // where the game being installed comes from: a player's name, or "" (the server)
        public static bool FromFile;      // it comes from a zip the player already had on this PC
        static readonly Dictionary<string, object[]> files = new Dictionary<string, object[]>();   // game: path, sha256, installed size
        public static int Sent;            // copies sent to other PCs since the window opened
        public static int Sending;         // copies being sent now
        public static string Error = "";   // the last thing that went wrong, for the window's detail
        public static bool Allowed = true; // the organisers let the PCs share games (Alanbix's last word on it)
        public static bool Paused;         // the player is in a match: nothing is sent meanwhile (Alanbix's last word on it)

        // ------------------------------------------------------------------ settings
        public static void Setup(string serverUrl, string alanbixUrl, string reportToken, string cacheDir)
        {
            server = serverUrl.TrimEnd('/'); alanbix = alanbixUrl.TrimEnd('/'); token = reportToken; cache = cacheDir;
            ServicePointManager.DefaultConnectionLimit = 64;   // the launcher keeps long polls open
            ServicePointManager.Expect100Continue = false;
            int workers, ports;
            ThreadPool.GetMinThreads(out workers, out ports);
            if (workers < 32) ThreadPool.SetMinThreads(32, Math.Max(ports, 32));
        }

        // Alanbix answers quickly or not at all: nothing here waits long for it
        class ShortWeb : WebClient
        {
            protected override WebRequest GetWebRequest(Uri address)
            {
                var r = base.GetWebRequest(address);
                r.Timeout = 15000;
                return r;
            }
        }

        static Dictionary<string, object> Call(string path, Dictionary<string, object> body)
        {
            body["token"] = token;
            using (var web = new ShortWeb())
            {
                web.Encoding = Encoding.UTF8;
                web.Headers[HttpRequestHeader.ContentType] = "application/json";
                string answer = web.UploadString(alanbix + "/lancommander/share" + path, Json.Serialize(body));
                return Json.Deserialize<Dictionary<string, object>>(answer) ?? new Dictionary<string, object>();
            }
        }

        static Dictionary<string, object> Bag(params object[] pairs)
        {
            var d = new Dictionary<string, object>();
            for (int i = 0; i + 1 < pairs.Length; i += 2) d[(string)pairs[i]] = pairs[i + 1];
            return d;
        }

        static string Text(Dictionary<string, object> d, string key)
        {
            object v;
            return d != null && d.TryGetValue(key, out v) && v != null ? Convert.ToString(v) : null;
        }

        static long Number(Dictionary<string, object> d, string key)
        {
            object v;
            if (d == null || !d.TryGetValue(key, out v) || v == null) return 0;
            try { return Convert.ToInt64(v); } catch { return 0; }
        }

        // ------------------------------------------------------------------ the copies on this PC
        public static string[] Games()
        {
            if (cache == null || !Directory.Exists(cache)) return new string[0];
            return Directory.GetFiles(cache, "*.zip").Select(f => Path.GetFileNameWithoutExtension(f))
                .Where(g => File.Exists(Path.Combine(cache, g + ".sha256"))).ToArray();
        }

        public static long CopiesSize()
        {
            long total = 0;
            foreach (string g in Games()) total += new FileInfo(Path.Combine(cache, g + ".zip")).Length;
            return total;
        }

        static object[] CopyList(IEnumerable<string> games)
        {
            var list = new List<object>();
            foreach (string g in games)
            {
                try
                {
                    list.Add(Bag("game", g, "sha256", File.ReadAllText(Path.Combine(cache, g + ".sha256")).Trim(),
                                 "size", new FileInfo(Path.Combine(cache, g + ".zip")).Length));
                }
                catch { }
            }
            return list.ToArray();
        }

        static DriveInfo Disk()
        {
            try { return new DriveInfo(Path.GetPathRoot(Path.GetFullPath(cache))); } catch { return null; }
        }

        // Tells Alanbix what this PC shares (all its copies when it serves them), what it dropped, and its disk.
        // In the background: the window never waits for it.
        public static void SendState(string[] dropped, string reason)
        {
            ThreadPool.QueueUserWorkItem(delegate (object o) { SendStateNow(dropped, reason); });
        }

        public static void SendStateNow(string[] dropped, string reason)
        {
            if (token == null) return;
            try
            {
                var body = Bag("url", ShareUrl, "copies", ShareUrl != null ? CopyList(Games()) : new object[0]);
                if (dropped != null && dropped.Length > 0)
                    body["dropped"] = dropped.Select(g => (object)Bag("game", g, "reason", reason)).ToArray();
                var disk = Disk();
                if (disk != null && disk.IsReady) body["disk"] = Bag("total", disk.TotalSize, "free", disk.AvailableFreeSpace);
                Dictionary<string, object> answer;
                lock (StateGate) { answer = Call("/state", body); }
                // The organisers may turn sharing off (or on again) while the window is open: Alanbix says so here
                object on;
                if (answer.TryGetValue("sharing", out on) && on is bool) Allowed = (bool)on;
                // and when the player's match begins or ends: no PC is sent here meanwhile, and a send under way stops
                Paused = answer.TryGetValue("paused", out on) && on is bool && (bool)on;
            }
            catch (Exception e) { Error = e.Message; }
        }

        static void Remove(string game)
        {
            foreach (string ext in new[] { ".zip", ".sha256" })
            {
                try { File.Delete(Path.Combine(cache, game + ext)); } catch { }
            }
        }

        // Drops copies (the oldest first, never the one named) until the disk has this much free. Returns the games dropped.
        static List<string> MakeRoom(long wanted, string spare)
        {
            var gone = new List<string>();
            var disk = Disk();
            if (disk == null) return gone;
            var copies = Games().Where(g => g != spare).OrderBy(g => File.GetLastWriteTimeUtc(Path.Combine(cache, g + ".zip"))).ToList();
            foreach (string g in copies)
            {
                if (disk.AvailableFreeSpace >= wanted) break;
                Remove(g);
                gone.Add(g);
            }
            return gone;
        }

        // "Free up space" and the cleaning: every copy goes
        public static int DropAll(string reason)
        {
            string[] games = Games();
            foreach (string g in games) Remove(g);
            try { foreach (string f in Directory.GetFiles(cache, "*.part")) File.Delete(f); } catch { }
            try { if (Directory.Exists(cache) && !Directory.EnumerateFileSystemEntries(cache).Any()) Directory.Delete(cache); } catch { }
            if (games.Length > 0) SendState(games, reason);
            return games.Length;
        }

        // ------------------------------------------------------------------ the LAN address
        // The address of the card that leads to the LAN's server (else the first card with a gateway)
        public static string LanAddress(string host)
        {
            try
            {
                using (var probe = new UdpClient())
                {
                    probe.Connect(host, 9);
                    var ip = ((IPEndPoint)probe.Client.LocalEndPoint).Address;
                    if (!IPAddress.IsLoopback(ip)) return ip.ToString();
                }
            }
            catch { }
            foreach (var card in NetworkInterface.GetAllNetworkInterfaces())
            {
                if (card.OperationalStatus != OperationalStatus.Up || card.NetworkInterfaceType == NetworkInterfaceType.Loopback) continue;
                var props = card.GetIPProperties();
                if (props.GatewayAddresses.Count == 0) continue;
                foreach (var a in props.UnicastAddresses)
                    if (a.Address.AddressFamily == AddressFamily.InterNetwork && !IPAddress.IsLoopback(a.Address)) return a.Address.ToString();
            }
            return null;
        }

        // Whether this address is a Wi-Fi card's. A PC on Wi-Fi does not share its copies: the server, on a cable,
        // sends a game far faster than it could (5 to 10 MB/s measured on 2.4 GHz)
        public static bool Wireless(string ip)
        {
            try
            {
                foreach (var card in NetworkInterface.GetAllNetworkInterfaces())
                    foreach (var a in card.GetIPProperties().UnicastAddresses)
                        if (a.Address.ToString() == ip) return card.NetworkInterfaceType == NetworkInterfaceType.Wireless80211;
            }
            catch { }
            return false;
        }

        // ------------------------------------------------------------------ launcher side
        public static int StartLauncher()
        {
            lock (Gate)
            {
                if (launcher != null) return Port;
                for (int p = 47100; p < 47120; p++)
                {
                    var listener = new HttpListener();
                    listener.Prefixes.Add("http://127.0.0.1:" + p + "/");
                    try { listener.Start(); }
                    catch { listener.Close(); continue; }
                    launcher = listener; Port = p;
                    var t = new Thread(delegate () { Loop(listener); });
                    t.IsBackground = true;
                    t.Start();
                    return p;
                }
                throw new InvalidOperationException("no free port for the relay");
            }
        }

        public static void StopLauncher()
        {
            lock (Gate)
            {
                if (launcher == null) return;
                try { launcher.Close(); } catch { }
                launcher = null; Port = 0; Current = "";
            }
        }

        static void Loop(HttpListener listener)
        {
            while (listener.IsListening)
            {
                HttpListenerContext ctx;
                try { ctx = listener.GetContext(); } catch { return; }
                ThreadPool.QueueUserWorkItem(delegate (object o)
                {
                    try
                    {
                        var m = Download.Match(ctx.Request.Url.AbsolutePath);
                        if (m.Success && ctx.Request.HttpMethod == "GET") GameDownload(ctx, m.Groups[1].Value.ToLowerInvariant());
                        else Forward(ctx);
                    }
                    catch (Exception e)
                    {
                        Error = e.Message;
                        try { ctx.Response.Abort(); } catch { }
                    }
                });
            }
        }

        static HttpWebRequest Create(string url, string method, int timeout)
        {
            var r = (HttpWebRequest)WebRequest.Create(url);
            r.Method = method;
            r.AllowAutoRedirect = false;
            r.Timeout = timeout;
            r.ReadWriteTimeout = 600000;
            return r;
        }

        static void CopyRequestHeaders(HttpListenerRequest from, HttpWebRequest to)
        {
            foreach (string k in from.Headers.AllKeys)
            {
                string v = from.Headers[k];
                switch (k.ToLowerInvariant())
                {
                    case "host": case "connection": case "content-length": case "transfer-encoding": case "keep-alive":
                    case "expect": case "proxy-connection": case "if-modified-since": case "range": case "date":
                        break;
                    case "content-type": to.ContentType = v; break;
                    case "accept": to.Accept = v; break;
                    case "user-agent": to.UserAgent = v; break;
                    case "referer": to.Referer = v; break;
                    default: to.Headers[k] = v; break;
                }
            }
        }

        static HttpWebResponse Answer(HttpWebRequest up)
        {
            try { return (HttpWebResponse)up.GetResponse(); }
            catch (WebException e)
            {
                var r = e.Response as HttpWebResponse;
                if (r == null) throw;
                return r;
            }
        }

        static void CopyResponseHeaders(HttpWebResponse r, HttpListenerResponse resp)
        {
            resp.StatusCode = (int)r.StatusCode;
            foreach (string k in r.Headers.AllKeys)
            {
                string v = r.Headers[k];
                switch (k.ToLowerInvariant())
                {
                    case "content-length": case "transfer-encoding": case "connection": case "keep-alive": case "server": case "date":
                        break;
                    case "content-type": resp.ContentType = v; break;
                    case "location": resp.RedirectLocation = v; break;
                    default: try { resp.Headers[k] = v; } catch { } break;
                }
            }
        }

        // Anything but a game's archive: straight to the server, as it comes
        static void Forward(HttpListenerContext ctx)
        {
            var req = ctx.Request;
            var resp = ctx.Response;
            var up = Create(server + req.RawUrl, req.HttpMethod, 600000);
            CopyRequestHeaders(req, up);
            if (req.HasEntityBody)
                using (var s = up.GetRequestStream()) { req.InputStream.CopyTo(s); }
            else if (req.HttpMethod == "POST" || req.HttpMethod == "PUT")
                up.ContentLength = 0;
            using (var r = Answer(up))
            {
                CopyResponseHeaders(r, resp);
                if (r.ContentLength >= 0) resp.ContentLength64 = r.ContentLength;
                else resp.SendChunked = true;
                if (req.HttpMethod != "HEAD")
                    using (var s = r.GetResponseStream()) { s.CopyTo(resp.OutputStream); }
                resp.Close();
            }
        }

        // A zip of the player's, already checked against the server's hash: the launcher's next download of that game
        // comes from it. Once only: a launcher that tries again gets the game from the LAN, as without the file.
        public static void UseFile(string game, string path, string sha256, long installed)
        {
            lock (files) { files[game.ToLowerInvariant()] = new object[] { path, sha256.ToLowerInvariant(), installed }; }
        }

        static void GameDownload(HttpListenerContext ctx, string game)
        {
            object[] own = null;
            lock (files) { if (files.TryGetValue(game, out own)) files.Remove(game); }
            if (own != null)
            {
                FileStream file = null;
                try { file = File.OpenRead((string)own[0]); } catch (Exception e) { Error = e.Message; }   // gone since: the server
                if (file != null)
                {
                    FromFile = true; Current = "";
                    using (file) Receive(ctx, file, game, null, null, (string)own[1], file.Length, (long)own[2]);
                    return;
                }
            }
            Dictionary<string, object> src = null;
            HttpWebResponse r = null;
            string transfer = null, peer = null, expected = null;
            long size = 0, installed = 0;
            for (int attempt = 0; attempt < 3 && r == null; attempt++)
            {
                try { src = Call("/source", Bag("game", game)); }
                catch (Exception e) { Error = e.Message; src = null; }   // Alanbix not there: the server, as without it
                transfer = Text(src, "transfer");
                expected = Text(src, "sha256");
                size = Number(src, "size");
                installed = Number(src, "installed");
                var from = src != null ? src["peer"] as Dictionary<string, object> : null;
                peer = from != null ? Text(from, "name") : null;
                if (from == null) break;
                try
                {
                    var up = Create(Text(from, "url") + "/archives/" + game, "GET", 5000);
                    up.Headers["X-Alanbix-Ticket"] = Text(from, "ticket");
                    r = (HttpWebResponse)up.GetResponse();
                }
                catch (Exception)
                {
                    // That PC left the LAN or closed its window: Alanbix names another source
                    try { Call("/done", Bag("transfer", transfer, "ok", false, "reason", "unreachable")); } catch { }
                    peer = null; transfer = null;
                }
            }
            if (r == null)
            {
                var up = Create(server + ctx.Request.RawUrl, "GET", 30000);
                CopyRequestHeaders(ctx.Request, up);
                r = Answer(up);
                if ((int)r.StatusCode != 200)
                {
                    // A refusal or an error of the server goes to the launcher as it is
                    using (r)
                    {
                        CopyResponseHeaders(r, ctx.Response);
                        using (var s = r.GetResponseStream()) { s.CopyTo(ctx.Response.OutputStream); }
                        ctx.Response.Close();
                    }
                    if (transfer != null) { try { Call("/done", Bag("transfer", transfer, "ok", false, "reason", "server")); } catch { } }
                    return;
                }
                if (size <= 0) size = r.ContentLength;
            }
            Current = peer ?? "";
            using (r) Receive(ctx, r.GetResponseStream(), game, transfer, peer, expected, size, installed);
        }

        static void Receive(HttpListenerContext ctx, Stream body, string game, string transfer, string peer,
                            string expected, long size, long installed)
        {
            // Room first: the game needs its installed size on this disk, and its copy on top when sharing
            Directory.CreateDirectory(cache);
            var dropped = new List<string>();
            var disk = Disk();
            if (disk != null && installed > 0 && disk.AvailableFreeSpace < installed + Margin)
                dropped.AddRange(MakeRoom(installed + Margin, game));
            bool keep = Keep && ShareUrl != null && size > 0;
            if (keep && disk != null)
            {
                long wanted = installed + size + Math.Max(Margin, disk.TotalSize / CopyShare);
                if (disk.AvailableFreeSpace < wanted) dropped.AddRange(MakeRoom(wanted, game));
                keep = disk.AvailableFreeSpace >= wanted;
            }
            if (dropped.Count > 0) SendState(dropped.ToArray(), "space");

            var resp = ctx.Response;
            string part = Path.Combine(cache, game + "." + DateTime.Now.Ticks + ".part");   // its own file: the launcher may retry meanwhile
            bool ok = false, gone = false, cut = false;
            long got = 0;
            string reason = "";
            string hash = null;
            try
            {
                using (var s = body)
                using (var outf = keep ? File.Create(part) : null)
                using (var sha = SHA256.Create())
                {
                    resp.StatusCode = 200;
                    resp.ContentType = "application/octet-stream";
                    if (size > 0) resp.ContentLength64 = size; else resp.SendChunked = true;
                    // From a PC or a file, the last mega-byte waits for the hash; from the server, nothing waits
                    int hold = (peer != null || FromFile) && expected != null ? Hold : 0;
                    var held = new byte[Hold];
                    int heldLen = 0;
                    var buf = new byte[1 << 20];
                    int n;
                    while (true)
                    {
                        try { n = s.Read(buf, 0, buf.Length); }
                        catch (Exception) { cut = true; break; }
                        if (n <= 0) break;
                        got += n;
                        sha.TransformBlock(buf, 0, n, null, 0);
                        if (outf != null) outf.Write(buf, 0, n);
                        int toSend = heldLen + n - hold;
                        if (toSend <= 0) { Buffer.BlockCopy(buf, 0, held, heldLen, n); heldLen += n; continue; }
                        int fromHeld = Math.Min(toSend, heldLen), fromBuf = toSend - fromHeld;
                        try
                        {
                            resp.OutputStream.Write(held, 0, fromHeld);
                            if (fromBuf > 0) resp.OutputStream.Write(buf, 0, fromBuf);
                        }
                        catch (Exception)
                        {
                            gone = true;   // the launcher let go: its own zip check found a damaged entry
                            break;
                        }
                        int remain = heldLen - fromHeld;
                        Buffer.BlockCopy(held, fromHeld, held, 0, remain);
                        Buffer.BlockCopy(buf, fromBuf, held, remain, n - fromBuf);
                        heldLen = remain + n - fromBuf;
                    }
                    sha.TransformFinalBlock(new byte[0], 0, 0);
                    hash = BitConverter.ToString(sha.Hash).Replace("-", "").ToLowerInvariant();
                    // Shorter than announced: the sender's window closed or its PC left the LAN, not a bad copy
                    bool whole = !gone && !cut && (size <= 0 || got == size);
                    if (whole)
                        ok = expected == null || hash == expected;
                    if (ok)
                    {
                        resp.OutputStream.Write(held, 0, heldLen);   // the last mega-byte, once the archive is the right one
                        resp.OutputStream.Close();
                    }
                    reason = gone ? "cancelled" : ok ? "" : whole ? "mismatch" : "unreachable";
                }
            }
            catch (Exception e) { Error = e.Message; reason = "unreachable"; ok = false; }
            if (!ok) { try { resp.Abort(); } catch { } }   // the launcher sees a cut archive and tries again
            Current = ""; FromFile = false;
            if (transfer != null) { try { Call("/done", Bag("transfer", transfer, "ok", ok, "reason", reason)); } catch (Exception e) { Error = e.Message; } }
            if (ok && keep)
            {
                try
                {
                    Remove(game);
                    File.Move(part, Path.Combine(cache, game + ".zip"));
                    File.WriteAllText(Path.Combine(cache, game + ".sha256"), hash);
                    SendState(null, null);
                }
                catch (Exception e) { Error = e.Message; }
            }
            try { if (File.Exists(part)) File.Delete(part); } catch { }
        }

        // ------------------------------------------------------------------ LAN side
        // bindAddress: none for every card (tests: 127.0.0.1, nothing reaches it from the LAN). PowerShell hands
        // its $null to a string as "": both mean none (once taken for an address, on every refresh: seen in a Windows VM)
        public static bool StartSharing(string lanUrl, string bindAddress)
        {
            lock (Gate)
            {
                if (peers == null)
                {
                    var listener = new TcpListener(string.IsNullOrEmpty(bindAddress) ? IPAddress.Any : IPAddress.Parse(bindAddress), SharePort);
                    try { listener.Start(); }
                    catch (Exception e) { Error = e.Message; return false; }
                    peers = listener;
                    var t = new Thread(delegate () { Accept(listener); });
                    t.IsBackground = true;
                    t.Start();
                }
                ShareUrl = lanUrl;
                Keep = true;
            }
            SendState(null, null);
            return true;
        }

        public static void StopSharing()
        {
            bool was;
            lock (Gate)
            {
                was = ShareUrl != null;
                Keep = false;
                ShareUrl = null;
                if (peers != null) { try { peers.Stop(); } catch { } peers = null; }
            }
            if (was) SendState(null, null);
        }

        // The window closes: Alanbix hears at once that this PC no longer serves its copies
        public static void Offline()
        {
            bool was = ShareUrl != null;
            StopSharing();
            if (was) SendStateNow(null, null);
        }

        static void Accept(TcpListener listener)
        {
            while (true)
            {
                TcpClient client;
                try { client = listener.AcceptTcpClient(); } catch { return; }
                ThreadPool.QueueUserWorkItem(delegate (object o) { try { Serve(client); } catch (Exception e) { Error = e.Message; } finally { client.Close(); } });
            }
        }

        static void Reply(Stream s, string status)
        {
            byte[] head = Encoding.ASCII.GetBytes("HTTP/1.1 " + status + "\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
            s.Write(head, 0, head.Length);
        }

        static void Serve(TcpClient client)
        {
            client.ReceiveTimeout = 10000;
            var s = client.GetStream();
            // The request's head, at most 8 KB: one line and a few headers
            var head = new StringBuilder();
            var one = new byte[1];
            while (head.Length < 8192 && !head.ToString().EndsWith("\r\n\r\n"))
            {
                if (s.Read(one, 0, 1) != 1) return;
                head.Append((char)one[0]);
            }
            string[] lines = head.ToString().Split(new[] { "\r\n" }, StringSplitOptions.None);
            string[] first = lines[0].Split(' ');
            string ticket = null;
            foreach (string line in lines)
                if (line.StartsWith("X-Alanbix-Ticket:", StringComparison.OrdinalIgnoreCase)) ticket = line.Substring(17).Trim();
            // From another PC's relay, in a header; from a launcher the organiser's frontal sent here, in the
            // address (a launcher does not take a header along a redirect)
            string target = first.Length == 3 ? first[1] : "";
            string byFrontal = null;
            int q = target.IndexOf('?');
            if (q >= 0)
            {
                foreach (string pair in target.Substring(q + 1).Split('&'))
                    if (pair.StartsWith("ticket=")) byFrontal = Uri.UnescapeDataString(pair.Substring(7));
                target = target.Substring(0, q);
            }
            if (ticket == null) ticket = byFrontal; else byFrontal = null;
            var m = first.Length == 3 && first[0] == "GET" ? Archive.Match(target) : Match.Empty;
            string game = m.Success ? m.Groups[1].Value : null;
            string path = game != null ? Path.Combine(cache, game + ".zip") : null;
            if (path == null || ticket == null || ShareUrl == null || !File.Exists(path)) { Reply(s, "404 Not Found"); return; }
            try { Call("/ticket", Bag("ticket", ticket, "game", game)); }
            catch (Exception) { Reply(s, "403 Forbidden"); return; }
            Interlocked.Increment(ref Sending);
            bool done = false;
            try
            {
                using (var f = File.OpenRead(path))
                {
                    byte[] ok = Encoding.ASCII.GetBytes("HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nContent-Length: " +
                                                       f.Length + "\r\nConnection: close\r\n\r\n");
                    s.Write(ok, 0, ok.Length);
                    // The player's match began: the send stops, the other PC takes the game from elsewhere (a copy
                    // cut short is not a bad one, see the launcher side)
                    var buf = new byte[1 << 20];
                    int n;
                    while (!Paused && (n = f.Read(buf, 0, buf.Length)) > 0) s.Write(buf, 0, n);
                    done = f.Position == f.Length;
                }
                if (done) Interlocked.Increment(ref Sent);
            }
            catch (IOException) { }
            finally { Interlocked.Decrement(ref Sending); }
            // Nobody else tells Alanbix this send is over: its slot frees now
            if (byFrontal != null) { try { Call("/sent", Bag("ticket", byFrontal, "ok", done)); } catch (Exception) { } }
        }
    }
}
