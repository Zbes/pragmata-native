package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.*;
import android.os.Process;
import android.os.SystemClock;
import android.view.View;
import java.io.*;
import java.net.URL;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.concurrent.ThreadLocalRandom;
import javax.net.ssl.HttpsURLConnection;

/** Full-window artwork behind the safe-area content. No ticker or network on the UI thread. */
final class PragmaBackdrop extends View {
    // Xbox Wire PRAGMATA features, credited in README. Never follow a redirect to another host.
    private static final String[] ART = {
        "https://xboxwire.thesourcemediaassets.com/sites/2/2026/04/HERO-1b219195d6bfa9d4a9f8.jpg",
        "https://xboxwire.thesourcemediaassets.com/sites/2/2025/06/PRAGMATA_SS-21-b3d869cb090058c1d21b.jpg",
        "https://xboxwire.thesourcemediaassets.com/sites/2/2026/03/vlcsnap-2026-03-16-14h10m48s855-c3d328a550fc51d4ac16.jpg",
        "https://xboxwire.thesourcemediaassets.com/sites/2/2025/06/PRAGMATA_SS-24-52a7a07d7fb597192ff8-1900x1080.jpg",
        "https://xboxwire.thesourcemediaassets.com/sites/2/2025/06/PRAGMATA_SS-12-58412a2c9fe16397796d-1900x1080.jpg"
    };
    private static final int LIMIT = 3 * 1024 * 1024;
    private static final String LAST = "last_art_v1";
    private static int session = -1;
    private final Bitmap fallback;
    private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final Rect src = new Rect();
    private final RectF dst = new RectF();
    private Bitmap image;
    private Shader shade;
    private boolean attempted;

    static View create(Context context) { return new PragmaBackdrop(context); }

    private PragmaBackdrop(Context c) {
        super(c);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inScaled = false;
        fallback = BitmapFactory.decodeResource(getResources(), R.drawable.pragmata, options);
        image = fallback;
        if (session < 0) {
            int previous = PragmaHome.local(c).getInt(LAST, -1);
            session = choose(ART.length, previous);
        }
    }

    // Called once per launcher process. Refreshing a job, rotating or resuming keeps the picture.
    static int choose(int count, int previous) {
        if (count <= 1) return 0;
        ThreadLocalRandom random = ThreadLocalRandom.current();
        if (previous < 0 || previous >= count) return random.nextInt(count);
        return (previous + 1 + random.nextInt(count - 1)) % count;
    }

    private final Runnable load = () -> {
        if (attempted || !isShown() || getWindowVisibility() != VISIBLE) return;
        attempted = true;
        Context app = getContext().getApplicationContext();
        new Thread(() -> {
            Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND);
            int selected = session;
            File dir = app.getCacheDir();
            Bitmap result = cached(dir, selected);
            if (result == null) result = fetch(dir, selected);
            if (result == null) {
                // Offline or source unavailable. Prefer any cached alternative to the bundled cover.
                for (int offset = 1; offset < ART.length; offset++) {
                    int other = (selected + offset) % ART.length;
                    result = cached(dir, other);
                    if (result != null) { selected = other; break; }
                }
            }
            if (result == null) return;
            final Bitmap ready = result;
            final int shown = selected;
            getContext().getMainExecutor().execute(() -> {
                if (!isAttachedToWindow()) return;
                session = shown;
                SharedPreferences prefs = PragmaHome.local(app);
                if (prefs.getInt(LAST, -1) != shown) prefs.edit().putInt(LAST, shown).apply();
                image = ready;
                fit(getWidth(), getHeight());
                invalidate();
            });
        }, "prg-cover").start();
    };

    @Override protected void onWindowVisibilityChanged(int visibility) {
        super.onWindowVisibilityChanged(visibility);
        removeCallbacks(load);
        // A successful quick launch usually leaves the screen before this delay.
        if (visibility == VISIBLE && !attempted) postDelayed(load, PragmaHome.quick(getContext()) ? 1200 : 80);
    }
    @Override protected void onDetachedFromWindow() {
        removeCallbacks(load);
        super.onDetachedFromWindow();
    }

    private static File target(File dir, int index) {
        return new File(dir, "prg-art-v1-" + index + ".jpg");
    }

    private static Bitmap decode(File file) {
        if (!file.isFile() || file.length() < 1024 || file.length() > LIMIT) return null;
        BitmapFactory.Options opt = new BitmapFactory.Options();
        opt.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(file.getPath(), opt);
        if (!"image/jpeg".equals(opt.outMimeType) || opt.outWidth < 640 || opt.outHeight < 350 ||
                opt.outWidth > 8192 || opt.outHeight > 4608 || opt.outHeight >= opt.outWidth) return null;
        opt.inJustDecodeBounds = false;
        opt.inSampleSize = 1;
        while (opt.outWidth / opt.inSampleSize > 2048 || opt.outHeight / opt.inSampleSize > 1200)
            opt.inSampleSize *= 2;
        opt.inPreferredConfig = Bitmap.Config.RGB_565;
        return BitmapFactory.decodeFile(file.getPath(), opt);
    }

    private static Bitmap cached(File dir, int index) {
        File file = target(dir, index);
        Bitmap bitmap = decode(file);
        if (bitmap == null && file.isFile()) file.delete();
        return bitmap;
    }

    private static Bitmap fetch(File dir, int index) {
        HttpsURLConnection conn = null;
        File tmp = null;
        try {
            conn = (HttpsURLConnection) new URL(ART[index]).openConnection();
            conn.setInstanceFollowRedirects(false);
            conn.setUseCaches(false);
            conn.setConnectTimeout(3500);
            conn.setReadTimeout(4500);
            conn.setRequestProperty("Accept", "image/jpeg");
            if (conn.getResponseCode() != 200) return null;
            long length = conn.getContentLengthLong();
            if (length > LIMIT) return null;
            tmp = File.createTempFile("prg-art-", ".part", dir);
            long until = SystemClock.elapsedRealtime() + 8000;
            try (InputStream input = conn.getInputStream(); OutputStream out = new FileOutputStream(tmp)) {
                byte[] buf = new byte[16384];
                int total = 0;
                for (int read; (read = input.read(buf)) != -1;) {
                    total += read;
                    if (total > LIMIT || SystemClock.elapsedRealtime() > until) return null;
                    out.write(buf, 0, read);
                }
                if (length >= 0 && total != length) return null;
            }
            Bitmap valid = decode(tmp);
            if (valid == null) return null;
            Files.move(tmp.toPath(), target(dir, index).toPath(), StandardCopyOption.REPLACE_EXISTING);
            return valid;
        } catch (IOException | RuntimeException ignored) {
            return null;
        } finally {
            if (conn != null) conn.disconnect();
            if (tmp != null) tmp.delete();
        }
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        fit(w, h);
    }

    private void fit(int w, int h) {
        if (w <= 0 || h <= 0 || image == null) return;
        boolean cover = image == fallback;
        // Crop the printed title from the square fallback. Scale to cover both axes, with no stretch.
        src.set(0, cover ? image.getHeight() / 4 : 0, image.getWidth(), image.getHeight());
        float scale = Math.max((float) w / src.width(), (float) h / src.height());
        float dx = (w - src.width() * scale) * .5f;
        float dy = (h - src.height() * scale) * .5f;
        dst.set(dx, dy, w - dx, h - dy);
        int[] tint = cover ? new int[]{0xc2031b32,0xb3041c33,0x9d071729}
                           : new int[]{0x9a031a30,0xa503192f,0x77051326};
        shade = new LinearGradient(0, 0, w, 0, tint, new float[]{0,.44f,1}, Shader.TileMode.CLAMP);
    }

    @Override protected void onDraw(Canvas canvas) {
        canvas.drawColor(0xff07192b);
        if (image == null || shade == null) return;
        paint.setShader(null);
        canvas.drawBitmap(image, src, dst, paint);
        paint.setShader(shade);
        canvas.drawRect(0, 0, getWidth(), getHeight(), paint);
    }
}
