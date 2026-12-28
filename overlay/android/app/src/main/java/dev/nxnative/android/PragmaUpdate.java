package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Button;

import org.json.JSONArray;
import org.json.JSONObject;
import javax.net.ssl.HttpsURLConnection;
import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;

/** Only the user's Update tap contacts GitHub. No game paths, logs or tokens leave the app. */
final class PragmaUpdate {
    static final class Policy {
        static final String APP = "dev.pragmata.zbes";
        static final String SIGNER = "c724e3c909b265915649d71355ebc268d2ed82d5972c6e3eab3a401f8412efd8";
        static final String REPO = "Zbes/pragmata-native";
        static final String API = "https://api.github.com/repos/" + REPO + "/releases/latest";
        static final String VERSION = "[0-9]{1,5}\\.[0-9]{1,5}(\\.[0-9]{1,5})?";
        static long version(String name) throws IOException {
            if (name == null || !name.matches(VERSION)) throw new IOException("version");
            String[] parts = name.split("\\.");
            long v = 0;
            for (int i=0; i<3; i++) v = v*100000 + (i<parts.length ? Integer.parseInt(parts[i]) : 0);
            return v;
        }
        static String asset(String tag) { return "pragmata-android-" + tag + ".apk"; }
        static String url(String tag) { return "https://github.com/" + REPO + "/releases/download/" + tag + "/" + asset(tag); }
        static boolean valid(String tag, String url, String digest, long size) {
            return tag.matches(VERSION) && url(tag).equals(url) && digest.matches("sha256:[0-9a-f]{64}")
                    && size > 0 && size <= (256L<<20);
        }
        static boolean redirect(URL u) {
            return "https".equals(u.getProtocol()) && u.getUserInfo()==null && (u.getPort()==-1 || u.getPort()==443)
                    && ("release-assets.githubusercontent.com".equals(u.getHost()) || "objects.githubusercontent.com".equals(u.getHost()));
        }
        static String hex(byte[] digest) {
            StringBuilder s = new StringBuilder();
            for (byte b : digest) s.append(String.format(Locale.ROOT,"%02x", b & 255));
            return s.toString();
        }
        static boolean compatible(String pkg, String name, String tag, long versionCode, long installed, String cert) {
            return APP.equals(pkg) && tag.equals(name) && versionCode > installed && SIGNER.equals(cert);
        }
    }

    static void check(Activity a) {
        if (!a.isFinishing() && !a.isDestroyed()) new PragmaUpdate(a).show();
    }
    private final Activity a;
    private final boolean ko;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final AlertDialog dialog;
    private final TextView text;
    private final ProgressBar progress;
    private Button action, close;
    private volatile boolean cancelled;
    private volatile HttpsURLConnection active;
    private volatile File apk;
    private String tag, digest;
    private long size;

    private String l(String k,String e) { return ko ? k : e; }
    private PragmaUpdate(Activity a) {
        this.a = a;
        ko = "ko".equals(a.getResources().getConfiguration().getLocales().get(0).getLanguage());
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int d = Math.round(20*a.getResources().getDisplayMetrics().density);
        box.setPadding(d,d/2,d,d/2);
        text = new TextView(a);
        text.setTextSize(16);
        progress = new ProgressBar(a,null,android.R.attr.progressBarStyleHorizontal);
        progress.setMax(100);
        box.addView(text);
        box.addView(progress, -1, d);
        dialog = new AlertDialog.Builder(a).setTitle(l("앱 업데이트","App update")).setView(box)
                .setPositiveButton(android.R.string.ok,null).setNegativeButton(android.R.string.cancel,null).create();
        dialog.setCanceledOnTouchOutside(false);
        dialog.setOnDismissListener(dlg -> {
            cancelled = true;
            HttpsURLConnection conn = active;
            File f = apk;
            if (conn != null || f != null) new Thread(() -> {
                if (conn != null) conn.disconnect();
                if (f != null) f.delete();
            }, "prg-update-close").start();
        });
    }
    private void show() {
        dialog.show();
        action = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
        close = dialog.getButton(AlertDialog.BUTTON_NEGATIVE);
        checking();
    }
    private void offer(String msg, String label, Runnable next) {
        dialog.setCancelable(true);
        close.setEnabled(true);
        close.setText(l("닫기","Close"));
        text.setText(msg);
        progress.setVisibility(View.GONE);
        action.setVisibility(next==null ? View.GONE : View.VISIBLE);
        if (next!=null) { action.setText(label); action.setOnClickListener(v -> next.run()); }
    }
    private boolean gone() { return cancelled || a.isDestroyed() || a.isFinishing(); }
    private void post(Runnable r) {
        ui.post(() -> { if (!gone() && dialog.isShowing()) r.run(); });
    }
    private interface Work { void run() throws Exception; }
    private void run(String message, boolean downloading, boolean installing, Work task) {
        action.setVisibility(View.GONE);
        text.setText(message);
        close.setText(android.R.string.cancel);
        close.setEnabled(!installing);
        dialog.setCancelable(!installing);
        progress.setVisibility(View.VISIBLE);
        progress.setIndeterminate(!downloading);
        progress.setProgress(0);
        new Thread(() -> {
            try { task.run(); }
            catch (Exception ex) {
                if (apk != null) apk.delete();
                if (gone()) return;
                String why = failure(ex, downloading, installing);
                post(() -> offer(why, l("다시 시도","Retry"), this::checking));
            } finally {
                if (gone() && apk != null) apk.delete();
            }
        },"prg-update").start();
    }
    private static final class Invalid extends IOException {}
    private static final class HttpFailure extends IOException {
        final int status;
        final boolean limited;
        HttpFailure(int status, HttpsURLConnection c) {
            this.status = status;
            // A plain 403 can also be an access denial.
            limited = status == 429 || (status == 403 &&
                    ("0".equals(c.getHeaderField("X-RateLimit-Remaining")) || c.getHeaderField("Retry-After") != null));
        }
    }
    private String failure(Exception ex, boolean downloading, boolean installing) {
        HttpFailure http = ex instanceof HttpFailure ? (HttpFailure)ex : null;
        String code = http != null ? "HTTP_" + http.status + (http.limited ? "_LIMIT" : "")
                : ex instanceof Invalid ? "VERIFY"
                : ex instanceof java.net.UnknownHostException ? "DNS"
                : ex instanceof java.net.SocketTimeoutException ? "TIMEOUT"
                : ex instanceof javax.net.ssl.SSLException ? "TLS"
                : ex instanceof java.net.SocketException ? "SOCKET"
                : ex instanceof org.json.JSONException ? "RESPONSE"
                : ex instanceof IOException ? "IO" : "OTHER";
        // Never log exception text, response bodies, headers or signed download URLs.
        android.util.Log.w("nxupdate", (installing ? "install " : downloading ? "download " : "check ") + code);
        if (installing) return l("설치 프로그램을 열지 못했어요.","Could not start installation.");
        if (ex instanceof Invalid) return l("업데이트 파일 검증에 실패했어요. 설치하지 않았어요.","Update verification failed. Nothing was installed.");
        if (http != null) {
            String status = " (HTTP " + http.status + ")";
            if (http.limited) return l("GitHub 요청 한도에 도달했어요. 잠시 후 다시 시도해 주세요.",
                    "GitHub rate limit reached. Please try again later.") + status;
            if (http.status == 403) return l("GitHub에서 요청을 거부했어요. 잠시 후 다시 시도해 주세요.",
                    "GitHub denied the request. Please try again later.") + status;
            return l("GitHub에서 요청을 처리하지 못했어요.","GitHub could not process the request.") + status;
        }
        if (!downloading && ex instanceof IOException)
            return l("GitHub에 연결하지 못했어요. 인터넷 연결을 확인해 주세요.","Could not reach GitHub. Check your internet connection.");
        if (!downloading) return l("업데이트 정보를 확인하지 못했어요.","Could not read the update details.");
        return l("GitHub 연결과 저장 공간을 확인해 주세요.","Check your GitHub connection and available storage.");
    }
    private HttpsURLConnection connect(String url, boolean binary) throws IOException {
        URL u = new URL(url);
        for (int i=0;i<4;i++) {
            if (gone()) throw new InterruptedIOException();
            HttpsURLConnection c = (HttpsURLConnection)u.openConnection();
            active = c;
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(10000);
            c.setReadTimeout(20000);
            c.setUseCaches(false);
            c.setRequestProperty("Cache-Control","no-cache");
            c.setRequestProperty("User-Agent","PRAGMATA-Android/" + BuildConfig.VERSION_NAME);
            c.setRequestProperty("Accept", binary ? "application/octet-stream" : "application/vnd.github+json");
            try {
                int code = c.getResponseCode();
                if (code == 200) return c;
                if (code < 100 || code > 599) throw new IOException();
                String next = c.getHeaderField("Location");
                if (!binary || next==null || (code!=301 && code!=302 && code!=303 && code!=307 && code!=308))
                    throw new HttpFailure(code, c);
                u = new URL(u, next);
                if (!Policy.redirect(u)) throw new Invalid();
            } catch (IOException | RuntimeException e) { c.disconnect(); throw e; }
            c.disconnect();
        }
        throw new Invalid();
    }
    private void checking() {
        run(l("GitHub에서 최신 버전을 확인하고 있어요.","Checking GitHub for updates…"),false,false,() -> {
            HttpsURLConnection c = connect(Policy.API,false);
            ByteArrayOutputStream body = new ByteArrayOutputStream();
            try (InputStream in = c.getInputStream()) {
                byte[] buf = new byte[8192];
                for (int n;(n=in.read(buf))!=-1;) {
                    if (gone() || body.size()+n > (1<<20)) throw new Invalid();
                    body.write(buf,0,n);
                }
            } finally { c.disconnect(); active=null; }
            JSONObject r = new JSONObject(new String(body.toByteArray(),StandardCharsets.UTF_8));
            tag = r.getString("tag_name");
            if (r.getBoolean("draft") || r.getBoolean("prerelease") || !tag.matches(Policy.VERSION)) throw new Invalid();
            if (Policy.version(tag)<=Policy.version(BuildConfig.VERSION_NAME)) {
                post(() -> offer(l("최신 버전을 사용 중이에요.","You’re up to date.") + "\nPRAGMATA Android " + BuildConfig.VERSION_NAME,null,null));
                return;
            }
            JSONArray assets = r.getJSONArray("assets");
            JSONObject target = null;
            for(int i=0; i<assets.length(); ++i) {
                JSONObject item=assets.getJSONObject(i);
                if(Policy.asset(tag).equals(item.optString("name"))) {
                    if (target!=null) throw new Invalid();
                    target=item;
                }
            }
            if (target==null || !"uploaded".equals(target.optString("state"))) throw new Invalid();
            size=target.optLong("size");
            String sha=target.optString("digest");
            if (!Policy.valid(tag,target.optString("browser_download_url"),sha,size)) throw new Invalid();
            digest=sha.substring(7);
            post(() -> offer("PRAGMATA Android " + BuildConfig.VERSION_NAME + " → " + tag + "\nGitHub · " +
                    String.format(Locale.ROOT,"%.1f MiB",size/1048576.0),l("다운로드","Download"),this::download));
        });
    }
    private void download() {
        String title = l("앱 다운로드 중","Downloading app");
        run(title,true,false,() -> {
            File dir = new File(a.getCacheDir(),"prg-update");
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException();
            File[] stale=dir.listFiles();
            if (stale!=null) for (File f:stale)
                if (f.getName().endsWith(".apk") && System.currentTimeMillis()-f.lastModified()>86400000L) f.delete();
            apk = File.createTempFile("prg-", ".apk", dir);
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            long bytes=0;
            int percent=-1;
            HttpsURLConnection c = connect(Policy.url(tag),true);
            try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(apk)) {
                byte[] buf=new byte[65536];
                for (int n;(n=in.read(buf))!=-1;) {
                    if (gone()) throw new InterruptedIOException();
                    if ((bytes+=n)>size) throw new Invalid();
                    sha.update(buf,0,n);
                    out.write(buf,0,n);
                    int now=(int)(bytes*100/size);
                    if (now!=percent) {
                        percent=now;
                        post(() -> { progress.setProgress(now); text.setText(title+" · "+now+"%"); });
                    }
                }
            } finally { c.disconnect(); active=null; }
            if (bytes!=size || !digest.equals(Policy.hex(sha.digest()))) throw new Invalid();
            post(() -> text.setText(l("앱 서명 확인 중","Checking app signature…")));
            verify();
            post(this::ready);
        });
    }
    private String signer(PackageInfo info) throws Exception {
        if (info==null || info.signingInfo==null) throw new Invalid();
        Signature[] certs=info.signingInfo.getApkContentsSigners();
        if (certs==null || certs.length!=1) throw new Invalid();
        return Policy.hex(MessageDigest.getInstance("SHA-256").digest(certs[0].toByteArray()));
    }
    @SuppressWarnings("deprecation")
    private void verify() throws Exception {
        PackageManager pm=a.getPackageManager();
        PackageInfo current=pm.getPackageInfo(a.getPackageName(),PackageManager.GET_SIGNING_CERTIFICATES);
        PackageInfo candidate=pm.getPackageArchiveInfo(apk.getAbsolutePath(),PackageManager.GET_SIGNING_CERTIFICATES);
        if (!Policy.APP.equals(current.packageName) || !Policy.SIGNER.equals(signer(current)) ||
                candidate==null || !Policy.compatible(candidate.packageName,candidate.versionName,tag,
                    candidate.getLongVersionCode(),current.getLongVersionCode(),signer(candidate)) ||
                candidate.applicationInfo==null || candidate.applicationInfo.minSdkVersion>android.os.Build.VERSION.SDK_INT)
            throw new Invalid();
    }
    private void ready() {
        String msg=l("다운로드와 서명 확인이 끝났어요. Android에서 업데이트를 확인해 주세요.",
                     "Download and signature verified. Confirm the update in Android.");
        offer("PRAGMATA Android "+tag+"\n"+msg,l("설치","Install"),() -> {
            if (!a.getPackageManager().canRequestPackageInstalls()) {
                new AlertDialog.Builder(a).setTitle(l("설치 권한","Install permission"))
                    .setMessage(l("설정에서 이 앱의 설치를 허용한 뒤 돌아와 설치를 다시 눌러 주세요.",
                        "Allow installs from this app in Settings. Return here and tap Install again."))
                    .setNegativeButton(android.R.string.cancel,null)
                    .setPositiveButton(l("설정 열기","Open settings"),(d,w) -> {
                        try { a.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+a.getPackageName()))); }
                        catch (RuntimeException e) {
                            offer(l("설치 권한 화면을 열지 못했어요.","Could not open installation settings."),l("다시 시도","Retry"),this::ready);
                        }
                    }).show();
                return;
            }
            run(l("Android 설치 프로그램 여는 중","Opening Android installer…"),false,true,() -> {
                verify();
                if (gone()) return;
                Updater.commit(a,apk,digest);
                post(dialog::dismiss);
            });
        });
    }
}
