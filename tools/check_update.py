"""Run the exact isolated Java update policy offline with accepted/rejected test inputs."""
from pathlib import Path
import subprocess as sp
import tempfile
import sys

app = Path(sys.argv[1]) / "android/app/src/main"
pkg = app / "java/dev/nxnative/android"
src = (pkg / "PragmaUpdate.java").read_text()
policy = src[src.index("    static final class Policy {"):src.index("    static void check(Activity a)")]
installer = (pkg / "Updater.java").read_text()
assert 'android.permission.REQUEST_INSTALL_PACKAGES' in (app / "AndroidManifest.xml").read_text()
assert 'PackageInstaller.SessionParams.USER_ACTION_REQUIRED' in installer
assert installer.index("!PragmaUpdate.Policy.hex(hash.digest()).equals(expected)") < installer.index("s.commit(sender.getIntentSender())")
assert 'r.getBoolean("draft") || r.getBoolean("prerelease")' in src
assert "bytes!=size || !digest.equals(Policy.hex(sha.digest()))" in src
assert "Policy.SIGNER.equals(signer(current))" in src and "signer(candidate)" in src
assert "getApkContentsSigners()" in src and "certs.length!=1" in src
assert "Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES" in src and "canRequestPackageInstalls()" in src
assert src.index("verify();") < src.index("Updater.commit(a,apk,digest)")
java = """
import java.io.IOException;
import java.net.URL;
import java.util.Locale;

class Check {
""" + policy + """
public static void main(String[] args) throws Exception {
    assert Policy.API.equals("https://api.github.com/repos/Zbes/pragmata-native/releases/latest");
    assert Policy.version("0.34") > Policy.version("0.9");
    assert Policy.version("0.34.1") > Policy.version("0.34");
    assert Policy.version("0.34.0") == Policy.version("0.34");
    assert Policy.version("1.0") > Policy.version("0.99");
    String url = "https://github.com/Zbes/pragmata-native/releases/download/0.34/pragmata-android-0.34.apk";
    String hash = "sha256:" + "a".repeat(64);
    assert Policy.valid("0.34",url,hash,34357304);
    assert !Policy.valid("0.34",url,hash,0);
    assert !Policy.valid("0.34",url,hash,Long.MAX_VALUE);
    assert !Policy.valid("0.34",url,"",300);
    assert !Policy.valid("0.34",url,"sha256:"+"z".repeat(64),300);
    assert !Policy.valid("0.34",url.replace("/Zbes/","/else/"),hash,300);
    assert !Policy.valid("0.34",url.replace(".apk",".zip"),hash,300);
    assert !Policy.valid("0.34-beta",Policy.url("0.34-beta"),hash,300);
    assert !Policy.valid("0.35",url,hash,300);
    assert Policy.redirect(new URL("https://release-assets.githubusercontent.com/package"));
    assert !Policy.redirect(new URL("http://release-assets.githubusercontent.com/package"));
    assert !Policy.redirect(new URL("https://release-assets.githubusercontent.com.evil.invalid/package"));
    assert !Policy.redirect(new URL("https://release-assets.githubusercontent.com@attacker.invalid/file"));
    assert Policy.hex(new byte[]{0,-1,1,15}).equals("00ff010f");
    String cert = "c724e3c909b265915649d71355ebc268d2ed82d5972c6e3eab3a401f8412efd8";
    String pkg = "dev.pragmata.zbes";
    assert Policy.compatible(pkg,"0.34","0.34",34,33,cert);
    assert !Policy.compatible(pkg,"0.34","0.34",34,33,"other");
    assert !Policy.compatible("other","0.34","0.34",34,33,cert);
    assert !Policy.compatible(pkg,"0.34","0.34",33,33,cert);
    assert !Policy.compatible(pkg,"0.34","0.34",32,33,cert);
    assert !Policy.compatible(pkg,"0.33","0.34",34,33,cert);
}}
"""
with tempfile.TemporaryDirectory() as d:
    source = Path(d) / "Check.java"
    source.write_text(java)
    sp.run(["javac", str(source)],check=True)
    sp.run(["java","-ea","-cp",d,"Check"],check=True)
print("PASS: PRAGMATA GitHub release identity, digest, package, signer, upgrade and installer guards")
