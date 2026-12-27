package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.Arrays;
import java.util.Map;

import static dev.nxnative.android.PragmataGraphics.*;

/** The single-title launcher writes the same per-title settings read by GameActivity and SidePanel.
 *  720p is the reconstructed output. The engine starts with 640 × 360 internal 3D at this setting.
 *  A 30 FPS limit is a ceiling on actual game frames. It does not guarantee 30 on the device. */
final class PragmaProfile {
    static final String ID = TITLE;
    private static final String INITIALIZED = "pragmata_profile_initialized";
    private static final String[] SCALERS = { NEXT, CLASSIC, "2", "4", "1" };

    private PragmaProfile() {}

    private static String gameKey(String key) { return Prefs.gameKey(key, ID); }
    private static String graphicsKey(String key) { return gameKey(pref(key)); }

    /** Called on launcher startup, including after updating the APK. Never reset saved choices here. */
    static void init(Context c) {
        if (!PragmataSettings.enabled(ID)) return;
        SharedPreferences p = Prefs.of(c);
        if (!p.getBoolean(INITIALIZED, false)) seed(p, false);
    }

    /** Explicit reset affects just these launcher options. It never clears saves, game paths or drivers. */
    static void reset(Context c) {
        if (PragmataSettings.enabled(ID)) seed(Prefs.of(c), true);
    }

    private static void seed(SharedPreferences p, boolean reset) {
        SharedPreferences.Editor edit = p.edit();
        for (Map.Entry<String, String> value : standaloneGraphics().entrySet()) {
            String key = graphicsKey(value.getKey());
            if (reset || !p.contains(key)) edit.putString(key, value.getValue());
        }
        // Unlike the global fps_cap, a per-game choice reaches DM_FPS_LIMIT on this profile.
        if (reset || !p.contains(gameKey("fps_cap"))) edit.putInt(gameKey("fps_cap"), 30);
        if (reset || !p.contains(gameKey("lang"))) edit.putString(gameKey("lang"), "ko");
        if (reset || !p.contains(gameKey("overlay"))) edit.putBoolean(gameKey("overlay"), true);
        if (reset || !p.contains(gameKey("lsfg"))) edit.putBoolean(gameKey("lsfg"), false);
        // Commit together before handing off to :game, which has its own preferences instance.
        edit.putBoolean(INITIALIZED, true).commit();
    }

    private static String read(Context c, String key) {
        String value = Prefs.of(c).getString(graphicsKey(key), null);
        // The full settings dialog can restore the inherited value.
        return value != null ? value : new PragmataSettings.RowValues(c, ID).effective(key);
    }

    static int output(Context c) { return "720p".equals(read(c, OUTPUT_PROFILE)) ? 720 : 864; }
    static void output(Context c, int lines) {
        if (lines != 720 && lines != 864) throw new IllegalArgumentException("output");
        PragmataSettings.set(c, ID, OUTPUT_PROFILE, lines + "p");
    }

    static int fps(Context c) {
        int cap = Prefs.paceCap(c, ID);
        return cap == 0 ? 60 : cap;
    }
    static void fps(Context c, int cap) {
        if (cap != 60 && cap != 45 && cap != 40 && cap != 30 && cap != 20)
            throw new IllegalArgumentException("fps");
        Prefs.fpsCap(c, ID, cap == 60 ? 0 : cap);
    }

    // 0 Original, 1 Optimized, 2 Performance.
    static int profile(Context c) {
        String value = read(c, RE_PROFILE);
        return "2".equals(value) ? 2 : "1".equals(value) ? 1 : 0;
    }
    static void profile(Context c, int mode) {
        if (mode < 0 || mode >= RE_PROFILES.length) throw new IllegalArgumentException("profile");
        PragmataSettings.set(c, ID, RE_PROFILE, RE_PROFILES[mode]);
    }

    // 0 GSR2 NEXT, 1 GSR2 Classic, 2 FSR 1, 3 FSR 3.1, 4 Bilinear.
    static int scaler(Context c) {
        String value = read(c, MODE);
        for (int i = 0; i < SCALERS.length; i++) if (SCALERS[i].equals(value)) return i;
        // Advanced GSR2 manual mode uses the same numeric value for both variants.
        return "1".equals(read(c, GSR2_QUALITY)) ? 0 : 1;
    }
    static void scaler(Context c, int choice) {
        if (choice < 0 || choice >= SCALERS.length) throw new IllegalArgumentException("scaler");
        PragmataSettings.set(c, ID, MODE, SCALERS[choice]);
    }

    static boolean hud(Context c) { return Prefs.overlay(c, ID); }
    static void hud(Context c, boolean on) { Prefs.overlay(c, ID, on); }

    /** null follows the phone. The game supplies translations for its supported languages. */
    static String language(Context c) { return Prefs.gameLang(c, ID); }
    static void language(Context c, String code) {
        if (code != null && !Arrays.asList(GameLanguage.CODES).contains(code))
            throw new IllegalArgumentException("language");
        Prefs.gameLang(c, ID, code);
    }
}
