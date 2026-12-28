package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.Arrays;
import java.util.Map;

import static dev.nxnative.android.PragmataGraphics.*;

/** The single-title launcher writes the same per-title settings read by GameActivity and SidePanel.
 *  HD modes use fixed 3D input, a 720p game target and a fitted presentation.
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
        // The old 558p identifier is retired. Preserve every manually tuned field.
        String output = graphicsKey(OUTPUT_PROFILE);
        if ("hd558".equals(p.getString(output, null))) {
            // Only the unmodified Balanced preset adopts the new shadow map size.
            boolean wasBalanced = fps(c)==30 && !Lsfg.on(c, ID);
            for (Map.Entry<String,String> e:elite(1).entrySet()) {
                if (OUTPUT_PROFILE.equals(e.getKey())) continue;
                String old = DETAIL[0].equals(e.getKey()) ? "768" : e.getValue();
                if (!old.equals(local(c,e.getKey(),null))) { wasBalanced=false; break; }
            }
            SharedPreferences.Editor update=p.edit().putString(output, "hd540");
            if (wasBalanced) update.putString(graphicsKey(DETAIL[0]),"512");
            update.commit();
        }
        if (!p.getBoolean(INITIALIZED, false)) seed(p, false);
    }

    /** Explicit reset affects just these launcher options. It never clears saves, game paths or drivers. */
    static void reset(Context c) {
        if (PragmataSettings.enabled(ID)) seed(Prefs.of(c), true);
    }

    private static void seed(SharedPreferences p, boolean reset) {
        SharedPreferences.Editor edit = p.edit();
        if (reset) {
            edit.remove("prg_qcom_alt").remove(gameKey("vk_pso_async"));
            edit.remove("prg_turnip_fast").remove("prg_frame_trace").putBoolean(gameKey("prg_lite"),true).putBoolean(gameKey("prg_gsr_fg"),false);
            for (String key:DETAIL) edit.remove(graphicsKey(key));
            for (String key:new String[]{PRESENT,VRS,QCOM_SAFE}) edit.remove(graphicsKey(key));
            edit.putBoolean(gameKey("stretch"),false).putInt(gameKey("picture_size"),100);
        }
        for (Map.Entry<String, String> value : elite(1).entrySet()) {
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

    private static String local(Context c, String key, String fallback) {
        return Prefs.of(c).getString(graphicsKey(key), fallback);
    }
    static boolean safe(Context c) { return !"0".equals(local(c,QCOM_SAFE,"1")); }
    static void safe(Context c, boolean on) { PragmataSettings.set(c,ID,QCOM_SAFE,on?"1":"0"); }
    static boolean alternate(Context c) { return Prefs.of(c).getBoolean("prg_qcom_alt",false); }
    static int compilerMode(Context c) { return !safe(c) ? 2 : alternate(c) ? 1 : 0; }
    static void compilerMode(Context c, int mode) {
        Prefs.of(c).edit().putBoolean("prg_qcom_alt",mode==1).putString(graphicsKey(QCOM_SAFE),mode==2?"0":"1").commit();
    }
    static boolean fast(Context c) { return Prefs.of(c).getBoolean("prg_turnip_fast",true); }
    static void fast(Context c,boolean v) { Prefs.of(c).edit().putBoolean("prg_turnip_fast",v).commit(); }
    static boolean trace(Context c) { return Prefs.of(c).getBoolean("prg_frame_trace",true); }
    static void trace(Context c,boolean v) { Prefs.of(c).edit().putBoolean("prg_frame_trace",v).commit(); }
    static boolean fullHd(Context c) { return hd(local(c,OUTPUT_PROFILE,"")); }
    static int size(Context c) {
        int i = Arrays.asList(SIZES).indexOf(read(c,OUTPUT_PROFILE));
        return i < 0 ? 1 : i;
    }
    static boolean canGsrFg(Context c) {
        int output=size(c);
        return fps(c)==30 && scaler(c)<=1 && (output==0 || (output>=2 && output<=4));
    }
    static void checkFg(Context c) {
        if(Lsfg.gsrMode(c,ID) && !canGsrFg(c)) Lsfg.engine(c,ID,0);
    }
    static void size(Context c,int choice) {
        SharedPreferences.Editor edit = Prefs.of(c).edit().putString(graphicsKey(OUTPUT_PROFILE),SIZES[choice]);
        if (hd(SIZES[choice])) {
            edit.putString(graphicsKey(RENDER_SCALE),"100").putString(graphicsKey(ASTRA_DRS),"0");
            if (!Arrays.asList(FILTERS).contains(read(c,PRESENT))) edit.putString(graphicsKey(PRESENT),"sgsr1");
        }
        edit.commit();
        checkFg(c);
    }
    static int filter(Context c) {
        int i = Arrays.asList(FILTERS).indexOf(read(c,PRESENT));
        return i < 0 ? (fullHd(c) ? 1 : 2) : i;
    }
    static void filter(Context c,int i) { PragmataSettings.set(c,ID,PRESENT,FILTERS[i]); }
    static boolean vrs(Context c) { return "1".equals(local(c,VRS,"0")); }
    static void vrs(Context c, boolean on) { PragmataSettings.set(c,ID,VRS,on?"1":"0"); }

    // Never relabel or overwrite existing choices at upgrade. Match the effective values.
    static int preset(Context c) {
        if (fps(c)!=30 || Lsfg.on(c,ID)) return -1;
        for(int i=0;i<PRESET_SIZES.length;i++){
            boolean same = true;
            for (Map.Entry<String,String> e:elite(i).entrySet()) {
                if (!e.getValue().equals(local(c,e.getKey(),null))) { same=false; break; }
            }
            if (same) return i;
        }
        return -1;
    }
    static void preset(Context c, int i) {
        SharedPreferences.Editor e = Prefs.of(c).edit();
        for (Map.Entry<String,String> entry:elite(i).entrySet())
            e.putString(graphicsKey(entry.getKey()),entry.getValue());
        e.putInt(gameKey("fps_cap"),30).putBoolean(gameKey("lsfg"),false)
            .putBoolean(gameKey("prg_lite"),true).putBoolean(gameKey("prg_gsr_fg"),false).putBoolean(gameKey("stretch"),false).putInt(gameKey("picture_size"),100).commit();
    }

    static String detail(Context c,int n) {
        return local(c,DETAIL[n],PLANS[profile(c)][n]);
    }
    static void detail(Context c,int n,String value) {
        // Custom detail requires an active engine profile. Snapshot the other values
        // first so changing just one field keeps every other row as displayed.
        SharedPreferences.Editor e = Prefs.of(c).edit();
        int base = profile(c);
        if (base == 0) e.putString(graphicsKey(RE_PROFILE),"1");
        for (int i=0;i<DETAIL.length;i++)
            e.putString(graphicsKey(DETAIL[i]),i==n ? value : detail(c,i));
        e.commit();
    }
    static boolean customDetail(Context c) {
        for(int i=0;i<DETAIL.length;i++) if(!detail(c,i).equals(PLANS[profile(c)][i]))return true;
        return false;
    }

    static int fps(Context c) {
        int cap = Prefs.paceCap(c, ID);
        return cap == 0 ? 60 : cap;
    }
    static void fps(Context c, int cap) {
        if (cap != 60 && cap != 45 && cap != 40 && cap != 30 && cap != 20)
            throw new IllegalArgumentException("fps");
        Prefs.fpsCap(c, ID, cap == 60 ? 0 : cap);
        checkFg(c);
    }

    // 0 Original, 1 Optimized, 2 Performance.
    static int profile(Context c) {
        String value = read(c, RE_PROFILE);
        return "2".equals(value) ? 2 : "1".equals(value) ? 1 : 0;
    }
    static void profile(Context c, int mode) {
        if (mode < 0 || mode >= RE_PROFILES.length) throw new IllegalArgumentException("profile");
        SharedPreferences.Editor e = Prefs.of(c).edit().putString(graphicsKey(RE_PROFILE),RE_PROFILES[mode]);
        for(String key:DETAIL)e.remove(graphicsKey(key));
        e.commit();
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
        checkFg(c);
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
