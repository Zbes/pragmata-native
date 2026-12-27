package dev.nxnative.android;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.UriPermission;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.widget.Toast;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Only the player initiates a transfer. A system picker creates a single document
 * in the player's Drive account (or a location of their choosing). No folder
 * enumeration, app-wide storage permission, account token or server is involved.
 */
final class PragmaDrive {
    private static final int CREATE = 0x5047;
    private static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    private static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    private static final String KEY = "run_log_export_uri";
    private static final String NAME = "PRAGMATA_latest.txt";
    private static final AtomicBoolean writing = new AtomicBoolean();

    private PragmaDrive() {}

    private static String l(Context c, String ko, String en) {
        return "ko".equals(c.getResources().getConfiguration().getLocales().get(0).getLanguage()) ? ko : en;
    }

    private static Uri saved(Context c) {
        String value = PragmaHome.local(c).getString(KEY, null);
        return value == null ? null : Uri.parse(value);
    }

    static boolean configured(Context c) { return saved(c) != null; }

    private static File latest(MainActivity a) {
        File log = LogProvider.newest(a, PragmaProfile.ID);
        if (log == null || !log.isFile() || log.length() == 0) {
            Toast.makeText(a, l(a, "실행 로그가 없습니다. 게임을 실행한 뒤 다시 시도하세요.",
                    "No run log yet. Launch the game first."), Toast.LENGTH_LONG).show();
            return null;
        }
        return log;
    }

    static void send(MainActivity a, boolean change) {
        if (writing.get()) {
            Toast.makeText(a, l(a, "로그 저장 중입니다.", "Already saving the log."), Toast.LENGTH_SHORT).show();
            return;
        }
        File log = latest(a);
        if (log == null) return;
        Uri old = saved(a);
        if (!change && old != null) {
            transfer(a, old, log, false, 0);
            return;
        }
        Intent pick = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("text/plain")
                .putExtra(Intent.EXTRA_TITLE, NAME)
                .addFlags(READ | WRITE | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        try {
            a.startActivityForResult(pick, CREATE);
        } catch (ActivityNotFoundException | SecurityException e) {
            share(a, log);
        }
    }

    static boolean result(MainActivity a, int request, int result, Intent data) {
        if (request != CREATE) return false;
        if (result != Activity.RESULT_OK || data == null) return true;
        File log = latest(a);
        if (log == null) return true;
        Uri uri = data.getData();
        if (uri == null || !"content".equals(uri.getScheme())) failed(a, log);
        else transfer(a, uri, log, true, data.getFlags());
        return true;
    }

    private static int persisted(ContentResolver resolver, Uri uri) {
        for (UriPermission p : resolver.getPersistedUriPermissions())
            if (uri.equals(p.getUri())) return (p.isReadPermission() ? READ : 0) | (p.isWritePermission() ? WRITE : 0);
        return 0;
    }

    private static void release(ContentResolver resolver, Uri uri) {
        if (uri == null) return;
        try {
            int mask = persisted(resolver, uri);
            if (mask != 0) resolver.releasePersistableUriPermission(uri, mask);
        } catch (RuntimeException ignored) { /* already removed */ }
    }

    private static void transfer(MainActivity a, Uri uri, File log, boolean fresh, int flags) {
        if (!writing.compareAndSet(false, true)) return;
        Context app = a.getApplicationContext();
        Uri before = saved(a);
        Toast.makeText(a, l(a, "로그 저장 중…", "Saving log…"), Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            ContentResolver resolver = app.getContentResolver();
            boolean ok = false, retained = false;
            try {
                if (fresh && (flags & WRITE) != 0) {
                    try { resolver.takePersistableUriPermission(uri, flags & (READ | WRITE)); }
                    catch (SecurityException | IllegalArgumentException ignored) { /* one-time grant */ }
                }
                int mask = persisted(resolver, uri);
                retained = (mask & WRITE) != 0;
                if (!fresh) {
                    if (!retained) throw new IOException("Document access expired");
                    // A deleted file must not silently reappear at a stale path.
                    if ((mask & READ) != 0) {
                        try (Cursor row = resolver.query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                            if (row == null || !row.moveToFirst()) throw new IOException("Destination unavailable");
                        }
                    }
                }
                write(app, uri, log);
                if (fresh) {
                    // Commit only after a successful close. Cancellation or a failed change keeps the old target.
                    PragmaHome.local(app).edit().putString(KEY, retained ? uri.toString() : null).apply();
                    if (!uri.equals(before)) release(resolver, before);
                }
                ok = true;
            } catch (IOException | RuntimeException e) {
                if (fresh && !uri.equals(before)) release(resolver, uri);
            } finally {
                writing.set(false);
            }
            boolean done = ok, linked = retained;
            a.runOnUiThread(() -> {
                if (a.isDestroyed() || a.isFinishing()) return;
                if (!done) { failed(a, log); return; }
                if (fresh) a.refresh();
                Toast.makeText(a, linked
                        ? l(a, "선택한 위치에 저장했어요. 동기화는 Drive에서 확인하세요.",
                                "Saved to your chosen location. Check sync in Drive.")
                        : l(a, "한 번만 저장됐어요. 다음에는 위치를 다시 선택하세요.",
                                "Saved once. Select a location again next time."), Toast.LENGTH_LONG).show();
            });
        }, "prg-log-export").start();
    }

    // Some cloud providers accept rwt but reject wt. Only retry opening, never a partial write.
    private static OutputStream open(ContentResolver r, Uri uri) throws IOException {
        OutputStream out;
        try { out = r.openOutputStream(uri, "wt"); }
        catch (FileNotFoundException | IllegalArgumentException | UnsupportedOperationException e) {
            out = r.openOutputStream(uri, "rwt");
        }
        if (out == null) throw new IOException("No output stream");
        return out;
    }

    static void write(Context app, Uri uri, File file) throws IOException {
        // Bound the snapshot to the run's current length even if the game is still appending.
        try (FileInputStream input = new FileInputStream(file)) {
            long remaining = input.getChannel().size();
            if (remaining <= 0) throw new IOException("Empty run log");
            try (OutputStream out = new BufferedOutputStream(open(app.getContentResolver(), uri))) {
                String header = "PRAGMATA Android | export v" + BuildConfig.VERSION_NAME
                        + " | " + file.getName() + "\n";
                out.write(header.getBytes(StandardCharsets.UTF_8));
                byte[] buf = new byte[32768];
                while (remaining > 0) {
                    int n = input.read(buf, 0, (int)Math.min(remaining, buf.length));
                    if (n < 0) throw new EOFException("Run log changed");
                    out.write(buf, 0, n);
                    remaining -= n;
                }
            }
        }
    }

    private static void failed(MainActivity a, File log) {
        new PadFocus.Builder(a)
                .setTitle(l(a, "로그를 저장하지 못했어요", "Could not save the log"))
                .setMessage(l(a, "원본 로그는 기기에 남아 있어요. Drive 연결과 저장 위치를 확인하세요.",
                        "Your original log is still on this device. Check Drive and the destination."))
                .setPositiveButton(l(a, "위치 다시 선택", "Choose location"), (d,w) -> send(a, true))
                .setNeutralButton(l(a, "Drive로 공유", "Share to Drive"), (d,w) -> share(a, log))
                .setNegativeButton(l(a, "취소", "Cancel"), null).show();
    }

    private static void share(MainActivity a, File log) {
        Uri uri = LogProvider.uri(log);
        Intent intent = new Intent(Intent.ACTION_SEND).setType("text/plain")
                .setPackage("com.google.android.apps.docs")
                .putExtra(Intent.EXTRA_STREAM, uri).addFlags(READ);
        intent.setClipData(ClipData.newRawUri(log.getName(), uri));
        try { a.startActivity(intent); }
        catch (ActivityNotFoundException | SecurityException e) { a.shareLog(log); }
    }
}
