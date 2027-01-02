#!/usr/bin/env python3
"""Merge the nine BOS fork .mpp bundles into one all-in-one bundle.

Priority order: first bundle wins entry conflicts. BUT classes that
differ between bundles are union-merged (fields/methods of all
versions, <clinit> bodies concatenated) instead of first-wins:
v1.0.1 showed 0 patches because HushFacebook patches call
AppCompatibilities.facebook(), which only its own version of that
class has, while hxreborn's version won the merge. The resulting
NoSuchMethodError is not caught by the patch loader, so the whole
bundle failed to load. v1.0.2 loaded but Facebook patching died the
same way inside a patch body: HushFacebook calls
BytecodeUtilsKt.superclassChain/returnEarly/addInstructionsAtControlFlowLabel,
which only its BytecodeUtilsKt has. The load test cannot see patch
bodies, so the build also reference-checks: every method/field
reference from a surviving class to a class that differed between
bundles must resolve in the merged version, or the build fails and
that class joins UNION_MERGE. Dex is rebuilt with d8 from the merged class
set, so dex and .class entries cannot disagree (Manager loads
patches from dex, patching runs the class files).
META-INF/morphe/patch-classes MUST be present: patcher 2.9 loads only
the classes the index names (v1.0.0 bug: no index, 0 patches).
After building, the bundle is load-tested on the JVM exactly like
the patch loader does; the build fails if any patch class fails.

v1.0.3 patched Facebook installed but closed immediately on open:
three bundles ship extensions/shared.mpe with incompatible contents
(Morphe 631 classes, HushFacebook 269, Piko 3991) and first-wins
kept Morphe's, so facebook.mpe referenced 19 shared classes (L10n,
diagnostics, HushfacebookPause, ...) that were not in the merged
shared extension. Runtime class names inside each shared.mpe are the
same, which is fine per-app, so later bundles' shared.mpe is renamed
per source (shared-hushfacebook.mpe, shared-piko.mpe) and the string
constant that loads it is rewritten in the few patch classes that
name it. Same trap would have hit Instagram/X.

v1.0.12 adds BOS-spicetify (Spotify, audited, local-server cut) and
BOS-busuu-patches (Busuu only). v1.0.6 adds BOS-VK-Zen and BOS-brave-patches. VK also ships a differing
extensions/shared.mpe, renamed shared-vk.mpe, but no VK patch class
references the generic SharedExtensionPatchKt loader (its class name
collides with Morphe's, which stays merged) and vk.mpe references no
shared-extension runtime classes, so there is no loader string to
rewrite: the renamed copy is preserved unused rather than silently
dropped. Brave ships only a unique extensions/brave.mpe, no shared.mpe.
The same audit found two older silent first-wins extension conflicts,
now renamed the same way: bearinmind vs Fakh extensions/extension.mpe
(Fakh apps such as LinkedIn were getting bearinmind's Maps extension)
and Morphe vs Piko extensions/all/versioncode/change-version-code.mpe.
LinkedIn patched with v1.0.5 (before that rename) installed but
closed immediately: its settings/hosted-screens hooks call
app.fakh.extension.linkedin classes that were not in the merged
extension. Re-patching with a current bundle is the fix; the build
now also validates that every extensions/*.mpe string named by a
patch class resolves to a shipped entry, so an extension rename
can never silently strand an app again.
Any other differing non-class entry (outside META-INF metadata) now
fails the build loudly instead of first-wins, except
generated/extensions/signature.dex: the merged SpoofSignaturePatchKt
loader class is Morphe's (first wins), so Morphe's signature.dex is
the matching copy for every bundle sharing that loader class name.

Facebook rollback (2026-12-17): Bos confirmed Facebook worked on
bundle 1.0.4 (BOS-Hushfacebook v0.28.0, no BOS branding yet). Every
later bundle closes on launch on his Find X9 Pro, including 1.0.34
"upstream restore" v0.28.3 with the glass source removed. Diffing the
1.0.4 and 1.0.36 assets showed the Facebook runtime changed in only
two ways: five in-app privacy settings defaulted on in v0.28.3
(hold analytics uploads / camera-roll processing / motion sensors,
don't send reel watch history, don't save search history) and BOS
branding string rewrites inside facebook.mpe/shared-hushfacebook.mpe
and the patch classes. So HushFacebook is pinned to the exact
v0.28.0 release and exempt from branding, making its extension and
patch classes byte-identical to the working 1.0.4 bundle. The
anti-tracker patches (Block ad telemetry, Disable Audience Network,
Hold back analytics uploads, Hide read receipts) keep their working
1.0.4 defaults; the five settings above return to upstream-off and
can be switched on inside the app once it opens. Do not unpin or
re-brand without a device test on Bos's phone.

Outlook rollback (2026-12-17): Bos confirmed Outlook opened only in
the early build (empty floating pill, bundle 1.0.4 era); every later
build closes on launch, including fail-open 1.0.27. The hxreborn fork
therefore reverts its Outlook extension and shared-glass extension
files byte-for-byte to commit 6989a0ff (upstream v1.107.0 code plus
the Remove Facebook and AdMob trackers patch), dropping the
empty-pill fixes, launch hardening and fail-open latch changes.
Kept: GmsCore / Hide navigation buttons / Add custom themes
default=false and Summarize AI switch off (they only deselect).
hxreborn is also exempt from BOS branding above, so its Outlook
entries match the working 1.0.4 bundle. Menu inside hxreborn apps
reads "hxreborn patches" again -- price of the exact rollback. Do
not re-apply Outlook/shared-glass changes or re-brand hxreborn
without a device test on Bos's phone.

LinkedIn rollback (2026-12-18): patched LinkedIn closes on launch
on Bos's phone; it was never confirmed working in the bundle.
Upstream amfakh/fakh-patches is still v2.32.2, exactly our fork
base, and every BOS change in the fork only turns patch/feature
defaults OFF (GmsCore, Anonymous, Ghost, Material You, lnkd.in
expand) -- those stay, GmsCore off is required without microG.
The remaining bundle-side difference from standalone fakh is BOS
branding rewrites inside extension.mpe and 102 patch classes, the
same suspect as Facebook/Outlook. So BOS-fakh is exempt from
branding: extension-fakh.mpe stays byte-identical to the fork
release (only the entry is renamed, loader strings rewritten).
Menu inside fakh apps reads "Fakh Patches" again. Do not re-brand
without a device test on Bos's phone.

1.0.70 adds 9292 + bol (Dutch App Patches, pinned upstream GitLab
v1.108.1, class entries only: the audited 9292/bol patches reference
no extension or resource files, and the rest of that 52 MB bundle is
other Dutch apps) and TikTok (BOS-HushFeed fork of SysAdminDoc
Hushfeed pinned to audited v0.88.0, TikTok 48.2.1; doubtful patches
default-off, privacy in-app switches default-on in the fork).
HushFeed/Dutch are exempt from BOS branding: byte-identical to the
audited builds, working apps beat branding. TikTok Lite
(com.zhiliaoapp.musically.go) is not allowlisted; dual-target
HushFeed patches are trimmed to TikTok in patches-list.json.
"""
import hashlib, json, os, re, shutil, struct, subprocess, sys, time, zlib
import urllib.request, zipfile
import xml.etree.ElementTree as ET

OWNER = "blazeaaa398-coder"
SOURCES = ["morphe-patches", "hxreborn-morphe-patches", "BOS-Hushfacebook",
           "BOS-piko", "bearinmindcat-morphe-patches", "PixelBoard", "BOS-fakh",
           "BOS-VK-Zen", "BOS-brave-patches", "BOS-spicetify",
           "BOS-busuu-patches", "BOS-komoot-patches", "BOS-amazon-patches",
           "BOS-lyfta-patches", "BOS-booking-patches",
           "BOS-symfonium-patches", "BOS-HushFeed", "BOS-dutch-patches",
           "BOS-Neptune"]
# Guard: a parallel merge.py edit once dropped BOS-HushTelegram (77 patches)
# from 1.0.20-1.0.27. Fail the build instead of silently losing a source.
EXPECTED_SOURCES = {
    "morphe-patches", "hxreborn-morphe-patches", "BOS-Hushfacebook",
    "BOS-piko", "bearinmindcat-morphe-patches", "PixelBoard", "BOS-fakh",
    "BOS-VK-Zen", "BOS-brave-patches", "BOS-spicetify",
    "BOS-busuu-patches", "BOS-komoot-patches", "BOS-amazon-patches",
    "BOS-lyfta-patches", "BOS-booking-patches", "BOS-symfonium-patches",
    "BOS-HushFeed", "BOS-dutch-patches", "BOS-Neptune",
}
if set(SOURCES) != EXPECTED_SOURCES:
    raise SystemExit(f"SOURCES drift: missing={EXPECTED_SOURCES-set(SOURCES)} extra={set(SOURCES)-EXPECTED_SOURCES}")
# Sources pinned to an exact release instead of latest (see docstring:
# Facebook rollback to the bundle-1.0.4 working HushFacebook v0.28.0).
# 1.0.43 candidate1: pins as 1.0.42 except BOS-Hushfacebook v0.29.1
# (upstream v0.29.0 + only BOS v0.28.0 deltas; Facebook 591.1.0.61.56,
# Manager 2.12.0+; v0.28.2/v0.28.3 crash-suspect experiments excluded,
# five privacy settings stay upstream-off, branding exempt) and
# BOS-HushFeed v0.90.0 (upstream v0.90.0, TikTok 48.3.3, Manager
# 2.12.0+; Advanced downloads/WebDAV BOS default-off, privacy switches
# default-on). piko/hxreborn pins unchanged in this candidate.
# Candidate only until device pass; patches-bundle.json stays on 1.0.42.
# 1.0.43 candidate2: + hxreborn BOS fork v1.111.1 (upstream v1.111.0,
# MovieBox/dashhook/aoneroom cut entirely, tracker/network defaults
# audited: Keepa sync, DeepSeek/CleverTanken GmsCore, mock locations,
# Proton guest mode off; Pepper/Proton anti-tracking on; Outlook/
# Meetup/shared-glass rollback byte-identical). piko pin unchanged
# v3.12.7 in this candidate. patches-bundle.json stays on 1.0.42.
# 1.0.46 candidate3: hxreborn BOS fork v1.112.4 (Outlook top fade
# header-tint gradient; candidate2 white gradient was invisible
# over the white list, candidate1 blur ghosted).
# 1.0.46 PROD: BOS-brave-patches v3.4.6 (Brave 1.101.68/1.101.67 targets,
# 1.101.66/1.101.63 kept, experimental; no patch-code/fingerprint changes,
# same 16 patches, Disable ads/telemetry + Strip tracking parameters on).
# Outlook 1.0.46-candidate5 (hxreborn v1.112.6) is NOT in prod: hxreborn pin
# stays v1.112.1 exactly as 1.0.45 until Bos verdict; candidate5 release and
# fork stay untouched. All other pins exactly as 1.0.45.
# 1.0.47 candidate1 (Outlook candidate6): pins exactly as prod 1.0.46
# (Brave v3.4.6 included) except hxreborn v1.112.1 -> v1.112.7 (top fade
# with no visible bottom line: 108dp band, 65-stop power masks, tint
# colour fading to the list background, background wash, blur strength
# ramping to zero). Prerelease only; patches-bundle.json stays on prod
# 1.0.46, candidate5 prerelease deleted.
# 1.0.45: hxreborn BOS fork v1.112.1 (upstream v1.112.0, MovieBox/dashhook
# cut, GmsCore default off with MicroG 8 default option, Proton Mail launcher
# icon + Duolingo linear progress default off). All other pins exactly as
# 1.0.44; the unreleased piko v3.13.2 pin / glass-bar guard from 5dbcc90 is
# reverted (no such piko release; X glass bar stays as shipped in 1.0.44).
# 1.0.62 PROD: BOS-brave-patches v3.4.22 (floating pill reverted to
# 1.0.60 bottom bar; pill+tab shifted right to the three-dot menu).
# 1.0.61 PROD: BOS-brave-patches v3.4.21 (floating round search pill,
# bottom shell removed, dynamic top bar and 1.0.59 icon kept).
# 1.0.60 PROD: BOS-brave-patches v3.4.20 (Dynamic site-coloured bars back,
# exact 1.0.50 mechanism; bottom strip sync and 1.0.59 icon kept).
# 1.0.59 PROD: BOS-brave-patches v3.4.19 (icon back to 1.0.57 look,
# top fade removed - Chromium paints the status zone itself, feature
# gated; Bars without site colour, bottom strip kept). Rest as 1.0.58.
# 1.0.58 PROD: BOS-brave-patches v3.4.18 (top bar really transparent:
# Chromium edge-to-edge top padding cleared; dock lion enlarged x1.22).
# Rest as 1.0.57.
# 1.0.57 PROD: BOS-brave-patches v3.4.17 (Brave dark icon gradient like
# the Phone icon: top lighter, bottom into shadow, gaps same gradient).
# Rest as 1.0.56.
# 1.0.56 PROD: BOS-brave-patches v3.4.16 (Brave transparent status bar,
# Muse fade ending at header top). Rest as 1.0.55.
# 1.0.55 PROD: BOS-brave-patches v3.4.15 (Brave search pill stays stock,
# only the bottom strip takes the colour around the address pill). Rest as 1.0.54.
# 1.0.54 PROD: BOS-brave-patches v3.4.14 (Brave bottom exactly one
# colour to the end of the screen: search pill, bar and navigation zone
# forced to the visible bar colour, no shade difference). Rest as 1.0.53.
# 1.0.53 PROD: BOS-brave-patches v3.4.13 (no dark strip under the Brave
# search bar: navigation contrast scrim off, bottom zone exactly the bar
# colour to the edge; top fade above header unchanged). Rest as 1.0.52.
# 1.0.52 PROD: BOS-brave-patches v3.4.12 (Muse-style bar fade top-only above
# website header, no bottom fade; header fully visible). Rest as 1.0.51.
# 1.0.51 PROD: BOS-brave-patches v3.4.11 (Muse-style bar fade default on, replaces
# Dynamic site-coloured bars: bars never take a site colour on any site; top fades
# into black dark / white light, bottom fades into search bar, no separating line;
# 18 Brave patches, pins else as 1.0.50).
# 1.0.50 PROD: BOS-brave-patches v3.4.10 (Dynamic site-coloured bars default on:
# status/top/bottom bars follow each site theme colour in dark mode/AMOLED too;
# 18 Brave patches, pins else as 1.0.49).
# 1.0.49 PROD: BOS-brave-patches v3.4.9 (Dark launcher icon high quality:
# supersampled soft recolour, smooth edges, no white fringe; pins else as 1.0.48).
# 1.0.48 PROD: BOS-brave-patches v3.4.8 (Dark launcher icon fully dark-filled:
# lion white face/gaps recoloured #262626; all other pins exactly as 1.0.47).
# 1.0.47 PROD: BOS-brave-patches v3.4.7 (Dark launcher icon default on,
# AMOLED black theme fix; 17 Brave patches). Outlook 1.0.47-candidate1
# (hxreborn v1.112.7) is NOT in prod: hxreborn pin back to v1.112.1
# exactly as 1.0.46, candidate prerelease untouched pending Bos verdict.
# 1.0.78 PROD: bear v2.10.84 (dump removed Maps+Gmail, glass search+bottom only) + morphe v2.8.7 (Maps icon exact Brave)
# 1.0.77 PROD: bear v2.10.83 + morphe v2.8.6 (Maps icon mirror Brave structure, glass rollback search+bottom)
# 1.0.74 PROD: bear v2.10.81 (PNG decoder 1/2/4/16-bit, Maps Day/night icon PatchException fix)
# 1.0.73 PROD: bear v2.10.80 (Maps chips surface, smooth, icon full replacement)
# 1.0.71 PROD: bear v2.10.79 (Maps search card restored, chips chipBackgroundColor, night icon resourceFile)
# 1.0.70 PROD: bear v2.10.74 (Maps glass inner surface dump-proven, night icon baked legacy gradient)
# 1.0.69 PROD: bear v2.10.73 (Maps chips/location/directions glass, night icon Brave method original pin)
# 1.0.68 PROD: bear v2.10.72 (Maps glass no outline/backing, night icon single-layer) + morphe v2.8.3 (YouTube triangle gradient)
# 1.0.67 PROD: morphe v2.8.2 (YouTube dark night app icon like Brave)
# 1.0.66 PROD: bear v2.10.70 (Maps icon gradient to edges, search/location/directions matte glass denser than capsule, night nav centred)
# 1.0.65 PROD: bear v2.10.69 (Maps icon full-bleed gradient HQ pin, no black
# frame; glass controls alpha-only original surfaces, no dark tray/oval); pins else as 1.0.64.
# 1.0.64 PROD: bear v2.10.68 (Maps night icon Brave/Phone gradient; glass
# search/chips/layers/compass/directions denser than bottom bar); pins else as 1.0.63.
# 1.0.63-candidate1: bear v2.10.66 (upstream v2.10.8, Drive with Waze opt-in), VK-Zen v1.3.1 (upstream v1.3.0),
# Booking v1.18.1 (upstream v1.18.0 Booking-only), hxreborn v1.112.8 (Proton/GmsCore
# cherry-pick from upstream v1.113.0 onto v1.112.1; menu/shared-glass refactor not taken).
# Prerelease candidate; patches-bundle.json stays on prod 1.0.62.
# 1.0.94 PROD: FCTV77 added to allowlist only (com.fctv77.app 3.0.325,
# fakh upstream v2.37.0 code audited clean 2027-01-02, Bos conditional
# approval "if clean, yes": 5 default-on bytecode stubs - Hide ads,
# Hide player ads, Fix app startup, Disable analytics, Disable P2P
# sharing; no endpoints/trackers/extension code. Code already in
# BOS-fakh v2.37.1, so no fork rebuild; pins else exactly as 1.0.93.
# Dual-target RBTV+ trimmed from shipped list by allowlist filter.)
# 1.0.93 PROD: BOS-fakh v2.37.1 only (upstream amfakh v2.37.0 audited
# clean 2027-01-02, approved by Bos: GitHub Keep Stars scroll position +
# Navigation bar bottom margin default-on local UI, Issue Forms dependsOn
# existing apiTokenPatch, Jira target now only 2026.24.3 XAPK, Smart Life/
# Tuya 7.14.6 versionCode correction; 37 BOS default-offs preserved,
# Add to Google Wallet off, LinkedIn untouched, check-updates absent).
# New upstream app FCTV77 NOT in allowlist (pending Bos confirm/reject).
# Pins else exactly as 1.0.92.
# 1.0.92 PROD: bear v2.12.88 (Gmail 2026.12.07 + drawer fix, Waze Hide
# share off, Maps multi-sender Waze alerts anti-spoof, launcher Change
# package name x2 off), hxreborn v1.112.13 (cherry-pick: Proton VPN Sort
# servers by latency in-app OFF, Proton accent, AliExpress 8.185.2 /
# rewards / sanitize share links, TradingView 1.20.89, Viber Disable AI
# suggest replies, Outlook 5.2649.3, MuscleWiki 3.3.0), BOS-VK-Zen v1.4.3
# (VK 10.4.1, Privacy toggles off, Blur control toggles off, Skip splash
# on), BOS-busuu-patches v1.3.13 (Photos Storage toolkit trash + Safe
# Offload stale-clearance fixes, kasimeka 1.3.5; Dark icon on /
# Translucent bars off unchanged). BOS-amazon-patches stays v1.6.6:
# v2.0.1.1 failed bundle RefCheck (its new shared MicroGSupportPatchKt
# transformations classes reference access$ methods the union-merged
# class lacks), so Amazon does not block 1.0.92. BOS-fakh stays
# v2.36.2. Pins else exactly as 1.0.91.
# 1.0.91 PROD: BOS-busuu-patches v1.3.12 fixes Photos Dark launcher icon
# decode (adaptive icon lives in res/mipmap-v26, not mipmap-anydpi; wide
# res/mipmap* + res/drawable* decode, night copy in mipmap-night-v26,
# known-name fallback instead of failing). Pins else as 1.0.90.
# 1.0.90 PROD: BOS-busuu-patches v1.3.11 fixes Photos Dark launcher icon
# and Translucent bars anchors (decode patterns mirrored on AMOLED patch,
# inset foreground handled); both failed to find resources on device in
# 1.0.89. Pins else as 1.0.89.
# 1.0.89 PROD: BOS-busuu-patches v1.3.10 adds Google Photos Dark launcher
# icon (default on: night-qualified adaptive icon, pinwheel foreground kept,
# white background swapped for the BOS Brave grey gradient) and Translucent
# bars (glass tint) (default off: bottom bar background translucent tint,
# no real blur possible in a patch). Pins else as 1.0.88.
# 1.0.88 PROD: BOS-busuu-patches v1.3.9 adds Google Photos Remove
# telemetry (default on, manifest-only: Clearcut/Primes/surveys Phenotype
# deregistration, Lifeboat/Install receivers and AD_ID permission removed,
# Firebase Analytics/Crashlytics and Cronet telemetry off) and migrates
# Photos GmsCore vendor app.revanced -> app.morphe (Morphe MicroG 8;
# kasimeka set expected MicroG RE 7 package, so Photos said GmsCore not
# installed with MicroG 8.0.2). Pins else
# as 1.0.87.
# 1.0.86 PROD: fix Google Photos compatibility metadata. Union-merge
# concatenated AppCompatibilities <clinit> bodies in source order, so
# BOS-amazon-patches (De-Vanced, restricted to Amazon) ran after
# BOS-busuu-patches and overwrote GOOGLE_PHOTOS with its 7.92/7.80
# targets; Manager showed those as recommended while the shipped
# kasimeka patches target 8.3/8.4 and failed on 7.92. Busuu clinit now
# runs last for AppCompatibilities, and Filter fails the build if the
# runtime Photos targets are not exactly 8.3/8.4. Pins as 1.0.85.
# 1.0.85 PROD: BOS-busuu-patches v1.3.5 (kasimeka v1.3.4 Busuu + Google
# Photos 8.3/8.4: Unlimited backup, GmsCore support, Storage toolkit,
# AMOLED on; Timeline folder filter, Custom branding off; AI models
# auto-download from Google CDN on launch, kept on at owner request;
# CIB Pay cut). bear Google Photos set (8.1) denied as duplicate.
# All other pins exactly as 1.0.84.
# 1.0.84 PROD: hxreborn v1.112.12 only (spoofSignature idempotent fix:
# AliExpress 8.182.2 reward patches + Spoof signature no longer fail with
# "Could not find string instruction: <package-name>" when the shared
# dependency executes more than once). All other pins exactly as 1.0.83.
# 1.0.83 PROD: bear v2.11.87 (upstream v2.11.1 Gmail avatar fix),
# hxreborn v1.112.11 (upstream v1.118 cherry-pick; Proton VPN Reconnect
# and Duolingo Accept last speaking try in-app OFF, DeepSeek Expert/Vision
# removed, changelog translation/MovieBox/DeepSeek Local API excluded),
# BOS-HushFeed v0.91.0 (TikTok 48.4.2 only, Manager 2.13.0+). Brave back
# to v3.4.24 exactly as 1.0.82 (v3.4.25 fix cancelled by Bos, not shipped).
# All other pins exactly as 1.0.82.
# 1.0.82-candidate1: hxreborn v1.112.10 (Proton VPN/Mail/Pass, Duolingo,
# Viber 29.11.2.0 cherry-pick; MovieBox/DeepSeek/AdConsent absent),
# BOS-Hushfacebook v0.30.1 (FB 591/589, Text/splash colors BOS-off,
# GmsCore Morphe MicroG 8, Manager 2.13.0+), BOS-brave-patches v3.4.24
# (telemetry write-filter, 8 new default-off, AMOLED off, approved look);
# pins else exactly as 1.0.81. Prerelease candidate;
# patches-bundle.json stays on prod 1.0.81.
PINNED_RELEASES = {'morphe-patches': 'v2.8.7', 'hxreborn-morphe-patches': 'v1.112.13', 'BOS-Hushfacebook': 'v0.30.1', 'BOS-piko': 'v3.13.1', 'bearinmindcat-morphe-patches': 'v2.12.88', 'PixelBoard': 'v1.5.54', 'BOS-fakh': 'v2.37.1', 'BOS-VK-Zen': 'v1.4.3', 'BOS-brave-patches': 'v3.4.24', 'BOS-spicetify': 'v1.5.1', 'BOS-busuu-patches': 'v1.3.13', 'BOS-komoot-patches': 'v2.8.2', 'BOS-amazon-patches': 'v1.6.6', 'BOS-lyfta-patches': 'v1.31.1', 'BOS-booking-patches': 'v1.19.1', 'BOS-symfonium-patches': 'v1.2.1', 'BOS-HushFeed': 'v0.91.0', 'BOS-dutch-patches': 'v1.108.1', 'BOS-Neptune': 'v1.22.3.1'}
# Sources exempt from BOS branding rewrites, so their entries stay
# byte-identical to the pinned release (Facebook rollback, docstring).
# hxreborn is exempt for the Outlook rollback below: branding rewrites
# inside its extension dex / patch classes are a launch-crash suspect
# on Bos's phone, so Outlook entries must match the working build.
NO_BRANDING_SOURCES = {"BOS-Hushfacebook", "hxreborn-morphe-patches",
                       "BOS-fakh", "BOS-HushFeed", "BOS-dutch-patches",
                       # Discord privacy fork: audited classes stay byte-identical.
                       "BOS-Neptune"}
# External pinned sources (not OWNER GitHub repos): Dutch App Patches
# lives on GitLab; pin the audited release and verify its sha256.
EXTERNAL_SOURCES = {
    "BOS-dutch-patches": {
        "tag": "v1.108.1",
        "mpp_url": "https://gitlab.com/johninnld/nl-morphe-patches/-/releases/v1.108.1/downloads/patches-1.108.1.mpp",
        "list_url": "https://gitlab.com/johninnld/nl-morphe-patches/-/raw/v1.108.1/patches-list.json",
        "sha256": "62f5e3d6c7dfe7b604fde781b8e07271051e8d237960bca43c262f1221043e45",
    },
}
# Sources whose non-class entries are all other apps' resources and
# extensions; only patch classes enter the bundle (see docstring).
CLASS_ONLY_SOURCES = {"BOS-dutch-patches"}
# Dutch: only the audited apps' classes (plus the one shared helper
# 9292's CompatibilityKt references) may enter; the other ~1500
# classes are other Dutch apps and reference extensions/resources
# that are not shipped (validate_extension_refs caught this).
CLASS_PREFIX_SOURCES = {
    "BOS-dutch-patches": ("patches/negentwee/", "patches/bol/",
                          "patches/shared/OriginalInputKt"),
}
VERSION = os.environ.get("VERSION", "1.0.0")
# Classes union-merged instead of first-wins. Only ones proven to break
# loading; merging everything differing (e.g. Gson) breaks ASM frame
# computation and risks clinit side effects. The load test below fails
# the build if another class starts breaking, then add it here.
UNION_MERGE = {
    "app/morphe/patches/shared/compat/AppCompatibilities.class",
    "app/morphe/util/BytecodeUtilsKt.class",
    # HushFeed's BytecodeUtilsKt superclassChain references its own
    # inner-class constructor (reference-check missing=1 in 1.0.70).
    "app/morphe/util/BytecodeUtilsKt$superclassChain$1.class",
    # hxreborn Viber patch calls getLocalesViber(), only its version has it.
    "app/morphe/patches/all/misc/resources/AddResourcesPatchKt.class",
    # Referenced by the union-added AddResourcesPatchKt methods above.
    "app/morphe/patches/all/misc/resources/AppLocale.class",
    "app/morphe/patches/all/misc/resources/AppLocale$Companion.class",
    "app/morphe/patches/all/misc/resources/TranslationsJson.class",
    # HushTelegram calls one()/definitionReaches()/writesReaching(),
    # only its versions have them (reference-check missing=4).
    "app/morphe/util/PatchContractsKt.class",
    "app/morphe/util/RegisterLivenessKt.class",
    # New audited forks (1.0.52) carry other library generations of
    # these classes; reference-check missing=12 without union merge.
    "app/morphe/patches/all/misc/extension/ExtensionHook.class",
    "app/morphe/patches/all/misc/extension/SharedExtensionPatchKt.class",
    "app/morphe/patches/all/misc/hex/Replacement.class",
    "app/morphe/patches/all/misc/resources/ResourceMappingPatchKt.class",
    "app/morphe/patches/all/misc/transformation/TransformInstructionsPatchKt.class",
    "app/morphe/patches/shared/misc/extension/ExtensionHook.class",
    "app/morphe/patches/shared/misc/extension/SharedExtensionPatchKt.class",
    "app/morphe/patches/shared/misc/gms/GmsCoreSupportPatchKt.class",
    "app/morphe/patches/all/misc/resources/ResourceElement.class",
    # 1.0.85 kasimeka Photos: DummyPreferenceScreen/CustomBranding
    # call kasimeka-only constructors/methods (reference-check missing=3).
    "app/morphe/patches/shared/misc/settings/preference/BasePreferenceScreen.class",
    "app/morphe/patches/shared/misc/settings/preference/BasePreferenceScreen$Screen.class",
    "app/morphe/util/ResourceUtilsKt.class",
}
# Extension entry conflicts: keep the first bundle's copy under the
# original name, rename the later bundles' copies and rewrite the
# loader string constants in the patch classes that name them
# (see docstring). VK has no loader rewrite, see docstring.
EXTENSION_RENAMES = {
    "BOS-Hushfacebook": [("extensions/shared.mpe",
                          "extensions/shared-hushfacebook.mpe")],
    "BOS-piko": [("extensions/shared.mpe", "extensions/shared-piko.mpe"),
                 ("extensions/all/versioncode/change-version-code.mpe",
                  "extensions/all/versioncode/change-version-code-piko.mpe")],
    "BOS-fakh": [("extensions/extension.mpe",
                  "extensions/extension-fakh.mpe")],
    "BOS-VK-Zen": [("extensions/shared.mpe", "extensions/shared-vk.mpe")],
    # New audited forks (1.0.52) ship extensions under names already
    # taken by earlier sources; rename theirs. Komoot/Amazon/Lyfta
    # patch classes name no extension directly, and the renamed
    # copies are dropped as unreferenced after the allowlist filter.
    "BOS-komoot-patches": [("extensions/instagram.mpe",
                            "extensions/instagram-komoot.mpe"),
                           ("extensions/shared.mpe",
                            "extensions/shared-komoot.mpe")],
    "BOS-amazon-patches": [("extensions/facebook.mpe",
                            "extensions/facebook-amazon.mpe"),
                           ("extensions/shared.mpe",
                            "extensions/shared-amazon.mpe")],
    "BOS-lyfta-patches": [("extensions/extension.mpe",
                           "extensions/extension-lyfta.mpe")],
    "BOS-symfonium-patches": [("extensions/extension.mpe",
                               "extensions/extension-symfonium.mpe")],
    "BOS-HushFeed": [("extensions/shared.mpe",
                      "extensions/shared-hushfeed.mpe")],
    # 1.0.85: kasimeka Photos shared extension collides with morphe's.
    "BOS-busuu-patches": [("extensions/shared.mpe",
                           "extensions/shared-busuu.mpe")],
    # BOS-Facebook-glass removed 2026-12-17: liquid glass tab bar made
    # Facebook close on launch on Find X9 Pro; Bos said drop it and keep
    # Facebook as upstream HushFacebook. Do not re-add without device test.
}
# Differing non-class entries allowed to stay first-wins (docstring).
ALLOWED_ENTRY_CONFLICTS = {"generated/extensions/signature.dex"}
STRING_REWRITES = {
    "BOS-Hushfacebook": {
        "app/morphe/patches/shared/misc/extension/SharedExtensionPatchKt.class":
            {"shared": "shared-hushfacebook"},
        "app/morphe/util/BundleVerifier.class":
            {"extensions/shared.mpe": "extensions/shared-hushfacebook.mpe"},
    },
    "BOS-piko": {
        "app/crimera/patches/instagram/misc/extension/SharedExtensionPatchKt.class":
            {"shared": "shared-piko"},
        "app/crimera/patches/newx/misc/extension/ExtensionPatchKt.class":
            {"shared": "shared-piko"},
        "app/crimera/patches/twitter/misc/extension/ExtensionPatchKt.class":
            {"shared": "shared-piko"},
        "app/morphe/patches/all/misc/updates/DisablePlayStoreUpdatesKt.class":
            {"extensions/all/versioncode/change-version-code.mpe":
             "extensions/all/versioncode/change-version-code-piko.mpe"},
    },
    # Every Fakh patch class that names its extension; "*" applies to
    # any class in the bundle whose string constants contain the key.
    "BOS-fakh": {
        "*": {"extensions/extension.mpe": "extensions/extension-fakh.mpe"},
    },
    "BOS-symfonium-patches": {
        "*": {"extensions/extension.mpe":
              "extensions/extension-symfonium.mpe"},
    },
    "BOS-HushFeed": {
        "app/morphe/patches/tiktok/misc/diagnostics/OwnClassesPatchKt.class":
            {"extensions/shared.mpe": "extensions/shared-hushfeed.mpe"},
        "app/morphe/util/BundleVerifier.class":
            {"extensions/shared.mpe": "extensions/shared-hushfeed.mpe"},
    },
    "BOS-busuu-patches": {
        "app/morphe/patches/shared/misc/extension/SharedExtensionPatchKt.class":
            {"shared": "shared-busuu"},
        "app/morphe/util/BundleVerifier.class":
            {"extensions/shared.mpe": "extensions/shared-busuu.mpe"},
    },
}

# BOS branding: settings menus inside patched apps must read
# "BOS patches", not the upstream patch-set name (Piko settings,
# hxreborn patches, Fakh Patches, Hushfacebook, Morphe settings...).
# Applied at merge time so every future bundle is branded the same
# way without rebuilding each fork. Only display strings are touched:
# resource values (addresources xml/json), patch-class string
# constants and same-length title strings inside extension dex.
# "Morphe Manager" (the manager app itself), URLs, package/class
# names and long license/disclaimer texts are left alone.
_BRAND_PHRASE = re.compile(
    r"\b(?:Piko|Fakh|hxreborn|HushFacebook|Hushfacebook|HushTelegram|"
    r"HushGram|HushMessenger|Morphe|VK Zen) "
    r"(?:Settings|settings|Patches|patches)\b")
def rename_branding(text):
    if text.strip() in ("Morphe", "Piko", "Fakh", "Hushfacebook",
                        "HushFacebook", "hxreborn"):
        return "BOS patches"
    text = _BRAND_PHRASE.sub("BOS patches", text)
    # Exact title values inside a whole resource file, where the
    # short-string Morphe rule below cannot see them.
    text = re.sub(r">(?:Morphe|Piko|Fakh|Hushfacebook|HushFacebook|hxreborn)<",
                  ">BOS patches<", text)
    text = re.sub(r'":\s*"(?:Morphe|Piko|Fakh|Hushfacebook|hxreborn)"',
                  '": "BOS patches"', text)
    text = re.sub(r"\bHush(?:Facebook|facebook|Telegram|Gram|Messenger)\b",
                  "BOS patches", text)
    text = re.sub(r"\bVK Zen\b", "BOS patches", text)
    text = re.sub(r"\b(?:Piko|Fakh|hxreborn)\b", "BOS", text)
    if len(text) < 160 and not re.search(
            r"license|NOTICE|endorsed|affiliated|trade ?names", text, re.I):
        text = re.sub(r"\bMorphe\b(?! Manager)", "BOS", text)
    return text

_SMALI_RE = re.compile(
    r";->|invoke-|sget-|sput-|iget-|iput-|const-string|new-instance|"
    r"check-cast|instance-of|move-result|return-object|"
    r"L[\w$]+(?:/[\w$]+)+;|\bapp\.[\w$]+(?:\.[\w$]+)+")

def rename_branding_string(s):
    """rename_branding for one string constant; skip identifiers.

    Display strings only. Anything that looks like code must pass
    through untouched: hxreborn patch classes embed whole smali
    snippets ("invoke-static { p0 }, Lapp/hxreborn/extension/...")
    which contain spaces, so the old "/"-without-space guard missed
    them and branding rewrote the descriptor to Lapp/BOS/... --
    309 broken classes in 1.0.8-1.0.14, Proton Authenticator /
    Mail / VPN / Pass and Outlook died at launch on missing
    app.BOS.extension classes. Branding stays in visible menus.
    """
    if "://" in s or s.startswith(("app.", "com.", "Lapp/", "extensions/")):
        return s
    if _SMALI_RE.search(s):
        return s
    if "/" in s and " " not in s:
        return s
    return rename_branding(s)

def validate_no_branded_descriptors(out_entries):
    """Fail if branding ever rewrites a class descriptor again."""
    bad = [name for name, data in out_entries.items()
           if name.endswith((".class", ".mpe", ".dex"))
           and b"Lapp/BOS/" in data]
    if bad:
        raise SystemExit(f"branded class descriptors Lapp/BOS/ in: {bad[:10]}")

# Same-length title replacements inside extension dex (.mpe). Dex
# string data keeps its length, so only the header checksum and
# signature need recomputing. Word-boundary guards keep class names
# like HushfacebookPause untouched.
_DEX_TITLES = [
    (rb"Hushfacebook", b"BOS patches "),
    (rb"HushFacebook", b"BOS patches "),
    (rb"HushTelegram", b"BOS patches "),
    (rb"hxreborn patches", b"BOS patches menu"),
    (rb"Fakh Patches", b"BOS patches "),
    (rb"Piko Settings", b"BOS patches  "),
    (rb"Piko settings", b"BOS patches  "),
    (rb"Morphe settings", b"BOS patches    "),
    (rb"Morphe Settings", b"BOS patches    "),
]
def rename_dex_titles(data):
    if data[:4] != b"dex\n":
        return data
    out = data
    for old, new in _DEX_TITLES:
        assert len(old) == len(new)
        # Not after "/" or ".": that is a class descriptor/package,
        # e.g. Lapp/.../Hushfacebook; -- display titles never are.
        out = re.sub(rb"(?<![A-Za-z0-9/.])" + old + rb"(?![A-Za-z0-9])",
                     new, out)
    if out == data:
        return data
    out = bytearray(out)
    # Dex header: checksum 8:12 (adler32 of 12:), signature 12:32
    # (SHA-1 of 32:), then file_size/header_size/endian_tag at 32:.
    # Writing the signature at 32:52 (the 1.0.8-1.0.10 bug) clobbered
    # endian_tag and broke every branded extension .mpe.
    out[12:32] = hashlib.sha1(bytes(out[32:])).digest()
    out[8:12] = struct.pack("<I", zlib.adler32(bytes(out[12:])) & 0xffffffff)
    validate_dex(bytes(out), "renamed extension")
    return bytes(out)


def validate_dex(data, name):
    """Fail the build on a corrupt dex instead of shipping it."""
    if data[:4] != b"dex\n":
        return
    if len(data) < 112:
        raise SystemExit(f"{name}: dex too short ({len(data)} bytes)")
    endian, = struct.unpack("<I", data[40:44])
    if endian != 0x12345678:
        raise SystemExit(f"{name}: invalid endian tag {endian:#010x}")
    if data[12:32] != hashlib.sha1(data[32:]).digest():
        raise SystemExit(f"{name}: dex signature mismatch")
    checksum, = struct.unpack("<I", data[8:12])
    if checksum != zlib.adler32(data[12:]) & 0xffffffff:
        raise SystemExit(f"{name}: dex checksum mismatch")


# --- Clean bundle allowlist (1.0.52, agreed with Bos 2026-12-18) ---
# Only these packages survive the merge. Everything else (304 junk
# apps, Reddit, Telegram/Plus Messenger, Waze, Keepa, ...) is dropped
# at build time: its patch classes leave the index and the dex, and
# unreferenced extensions are removed. Universal patches (no package:
# Clone app, Spoof signature, Override certificate pinning, Change
# installer source, Disable Play Store updates) survive only if a kept
# patch depends on them; they are not selectable on their own.
ALLOWLIST_PACKAGES = {
    # Core 17
    "com.google.android.youtube", "com.facebook.katana",
    "com.twitter.android", "com.instagram.android",
    "com.linkedin.android", "com.google.android.apps.maps",
    "ch.protonvpn.android", "ch.protonmail.android",
    "proton.android.pass", "proton.android.authenticator",
    "com.brave.browser", "com.microsoft.office.outlook",
    "com.vkontakte.android", "com.google.android.gm",
    "com.spotify.music", "com.google.android.inputmethod.latin",
    "com.busuu.android.enc",
    # Other 28
    "com.google.android.apps.youtube.music", "com.github.android",
    "com.deepseek.chat", "com.viber.voip",
    "com.tippingcanoe.peppernl", "com.bereal.ft",
    "net.techet.netanalyzerlite.an", "ch.protonvpn.android.reproducible",
    "com.tuya.smart", "com.tuya.smartlife",
    "com.alibaba.aliexpresshd", "com.tradingview.tradingviewapp",
    "org.localsend.localsend_app", "proton.android.pass.fdroid",
    "com.alltrails.alltrails", "ai.perplexity.app.android",
    "com.duolingo", "com.atlassian.android.confluence.core",
    "com.atlassian.android.jira.core", "me.proton.android.lumo",
    "com.checkitt", "com.google.android.apps.photos",
    "com.musclewiki.macro", "com.yelp.android",
    "com.bittorrent.client", "com.utorrent.client",
    "com.poe.android", "com.streetwriters.notesnook",
    # New audited additions 2026-12-18
    "de.komoot.android", "com.amazon.mShop.android.shopping",
    "com.booking", "com.lyfta", "app.symfonik.music.player",
    # 1.0.70 audited additions: 9292, bol, TikTok
    "nl.negentwee", "com.bol.shop", "com.zhiliaoapp.musically",
    # BOS Meetup 2026-12-19: disable tracking + glass bottom bar only
    "com.meetup",
    # ColorOS CN clone packages removed 2026-12-25 (1.0.42 candidate1):
    # stock ColorOS apps are used as-is; clone patches are stripped
    # from the bearinmindcat fork and must not re-enter via allowlist.
    # BOS Discord privacy-only 2026-12-24: five privacy patches +
    # Custom branding default-off, Discord 358.15 only (BOS-Neptune
    # v1.22.3.1, fork of Neptune 1.22.3 with all features removed).
    "com.discord",
    # FCTV77 2027-01-02: audited clean (bos-fctv77-audit-2027-01-02.md),
    # Bos conditional approval; 5 ad/analytics/P2P-blocking stubs only.
    "com.fctv77.app",
}
# Patch-level denylist (name, package): the old hoomans Symfonium
# "Unlock premium" (14.1.0) is superseded by the audited TgSeed set
# in BOS-symfonium-patches; keeping both would duplicate the app.
DENY_PATCHES = {("Unlock premium", "app.symfonik.music.player"),
                # 1.0.85: bear Google Photos set (target 8.1) superseded by
                # kasimeka set in BOS-busuu-patches v1.3.5 (8.3/8.4); drop
                # duplicates.
                ("Hide AI", "com.google.android.apps.photos"),
                ("Hide promos", "com.google.android.apps.photos"),
                ("Remove telemetry", "com.google.android.apps.photos"),
                ("Add microG-RE support", "com.google.android.apps.photos")}
# New audited forks are multi-app repos; only the audited target app
# may enter the bundle from them. Without this, e.g. De-Vanced
# Facebook patches and brosssh Instagram patches (unaudited) would
# ride in because Facebook/Instagram are allowlisted.
RESTRICTED_SOURCES = {
    "BOS-komoot-patches": {"de.komoot.android"},
    "BOS-amazon-patches": {"com.amazon.mShop.android.shopping"},
    "BOS-lyfta-patches": {"com.lyfta"},
    "BOS-booking-patches": {"com.booking"},
    "BOS-symfonium-patches": {"app.symfonik.music.player"},
    # Dutch bundle covers 87 packages; only audited 9292 + bol may enter
    # (its Gboard/Maps/Spotify/... patches must not ride in).
    "BOS-dutch-patches": {"nl.negentwee", "com.bol.shop"},
    "BOS-Neptune": {"com.discord"},
}

FILTER_JAVA = r'''
import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import java.lang.reflect.*;
public class Filter {
  static Object call(Object o, String m) throws Exception {
    return o.getClass().getMethod(m).invoke(o);
  }
  public static void main(String[] a) throws Exception {
    // a: classesJar indexFile allowFile denyFile keepOut inventoryOut
    //    sourceFile restrictedFile
    Set<String> allow = new HashSet<>(Files.readAllLines(Path.of(a[2])));
    Set<String> deny = new HashSet<>(Files.readAllLines(Path.of(a[3])));
    List<String> names = new ArrayList<>();
    for (String l : Files.readAllLines(Path.of(a[1]))) {
      l = l.trim(); if (!l.isEmpty()) names.add(l);
    }
    URLClassLoader cl = new URLClassLoader(
        new URL[]{new File(a[0]).toURI().toURL()}, Filter.class.getClassLoader());
    Class<?> patchCls = Class.forName("app.morphe.patcher.patch.Patch", true,
        Filter.class.getClassLoader());
    Map<Object,String> patchClass = new IdentityHashMap<>();
    Map<String,List<Object>> byClass = new LinkedHashMap<>();
    Set<String> failed = new HashSet<>();
    for (String n : new LinkedHashSet<>(names)) {
      List<Object> found = new ArrayList<>();
      try {
        Class<?> c = cl.loadClass(n);
        for (Field f : c.getFields())
          if (patchCls.isAssignableFrom(f.getType()) && Modifier.isStatic(f.getModifiers())) {
            Object v = f.get(null); if (v != null) found.add(v);
          }
        for (Method m : c.getMethods())
          if (patchCls.isAssignableFrom(m.getReturnType()) && m.getParameterCount() == 0
              && Modifier.isStatic(m.getModifiers())) {
            Object v = m.invoke(null); if (v != null) found.add(v);
          }
      } catch (Throwable t) {
        // A junk patch class from a multi-app fork can fail to load
        // after first-wins class merging (e.g. brosssh Instagram
        // library vs Morphe ExtensionHook). Dropping it is the point
        // of the allowlist; a target-app class failing is fatal.
        Throwable cause = (t instanceof InvocationTargetException
            && t.getCause() != null) ? t.getCause() : t;
        System.out.println("filter-load-fail " + n + " -> " + cause);
        String low = n.toLowerCase();
        for (String marker : new String[]{"komoot", "amazon", "lyfta",
             "booking", "symfonium", "tiktok", "negentwee", "patches.bol."})
          if (low.contains(marker))
            throw new IllegalStateException("target patch class failed: " + n, cause);
        failed.add(n);
        found.clear();
      }
      byClass.put(n, found);
      for (Object v : found) patchClass.putIfAbsent(v, n);
    }
    Map<Object,List<String>> pkgs = new IdentityHashMap<>();
    Map<Object,String> pname = new IdentityHashMap<>();
    for (Object v : patchClass.keySet()) {
      pname.put(v, (String) call(v, "getName"));
      List<String> ps = new ArrayList<>();
      List<?> compatList = (List<?>) call(v, "getCompatibility");
      if (compatList == null) compatList = List.of();
      for (Object compat : compatList) {
        Object pkg = call(compat, "getPackageName");
        if (pkg != null) ps.add((String) pkg);
      }
      pkgs.put(v, ps);
    }
    Map<String,String> classSource = new HashMap<>();
    for (String l : Files.readAllLines(Path.of(a[6]))) {
      String[] parts = l.split("\t");
      if (parts.length == 2) classSource.put(parts[0], parts[1]);
    }
    Map<String,Set<String>> restricted = new HashMap<>();
    for (String l : Files.readAllLines(Path.of(a[7]))) {
      String[] parts = l.split("\t");
      if (parts.length == 2)
        restricted.computeIfAbsent(parts[0], k -> new HashSet<>()).add(parts[1]);
    }
    Set<String> restrictedDrop = new HashSet<>();
    for (var e : byClass.entrySet()) {
      Set<String> targets = restricted.get(classSource.get(e.getKey()));
      if (targets == null) continue;
      for (Object v : e.getValue()) {
        List<String> ps = pkgs.getOrDefault(v, List.of());
        if (!ps.isEmpty() && !targets.containsAll(ps))
          restrictedDrop.add(e.getKey());
      }
    }
    if (!restrictedDrop.isEmpty())
      System.out.println("restricted-source classes dropped: "
          + restrictedDrop.size());
    Set<Object> kept = Collections.newSetFromMap(new IdentityHashMap<>());
    Deque<Object> queue = new ArrayDeque<>();
    for (Object v : patchClass.keySet()) {
      if (restrictedDrop.contains(patchClass.get(v))) continue;
      boolean denied = false;
      for (String pkg : pkgs.get(v))
        if (deny.contains(pname.get(v) + "\t" + pkg)) denied = true;
      if (denied) continue;
      for (String pkg : pkgs.get(v))
        if (allow.contains(pkg) && kept.add(v)) queue.add(v);
    }
    while (!queue.isEmpty()) {
      Object v = queue.poll();
      Set<?> deps = (Set<?>) call(v, "getDependencies");
      if (deps == null) deps = Set.of();
      for (Object dep : deps)
        if (kept.add(dep)) queue.add(dep);
    }
    // Guard (1.0.86): runtime compatibility metadata must match the
    // shipped patch set. Union-merged AppCompatibilities once let a
    // restricted source overwrite GOOGLE_PHOTOS with 7.92/7.80 while
    // patches-list.json said 8.3/8.4; Manager recommended 7.92 and
    // patching failed. Fail the build instead of shipping that.
    for (Object v : kept) {
      if (!pkgs.getOrDefault(v, List.of())
              .contains("com.google.android.apps.photos")) continue;
      Set<String> versions = new TreeSet<>();
      List<?> compatList = (List<?>) call(v, "getCompatibility");
      if (compatList != null) for (Object compat : compatList) {
        if (!"com.google.android.apps.photos".equals(call(compat, "getPackageName")))
          continue;
        List<?> targets = (List<?>) call(compat, "getTargets");
        if (targets != null) for (Object t : targets)
          versions.add(String.valueOf(call(t, "getVersion")));
      }
      System.out.println("photos-compat " + pname.get(v) + " " + versions);
      if (!versions.equals(Set.of("8.3.0.1032258758", "8.4.0.1038368332")))
        throw new IllegalStateException(
            "Google Photos runtime targets " + versions + " for "
            + pname.get(v) + ", expected 8.3/8.4 kasimeka set");
    }
    Set<String> keepClasses = new TreeSet<>();
    int mixed = 0;
    try (BufferedWriter inv = Files.newBufferedWriter(Path.of(a[5]))) {
      for (var e : byClass.entrySet()) {
        boolean keep = e.getValue().isEmpty() && !failed.contains(e.getKey())
            && !restrictedDrop.contains(e.getKey());
        for (Object v : e.getValue()) if (kept.contains(v)) keep = true;
        if (keep) keepClasses.add(e.getKey());
        boolean hasKept = false, hasJunk = false;
        for (Object v : e.getValue()) {
          if (kept.contains(v)) hasKept = true;
          else if (!pkgs.getOrDefault(v, List.of()).isEmpty()) hasJunk = true;
          inv.write(e.getKey() + "\t" + pname.get(v) + "\t" + call(v, "getDefault")
              + "\t" + String.join(",", pkgs.get(v)) + "\t"
              + (kept.contains(v) ? "keep" : "drop") + "\n");
        }
        if (hasKept && hasJunk) mixed++;
      }
    }
    Files.write(Path.of(a[4]), keepClasses);
    System.out.println("filter classes total=" + byClass.size()
        + " keep=" + keepClasses.size()
        + " patches total=" + patchClass.size() + " keep=" + kept.size()
        + " mixedClasses=" + mixed);
    for (Object v : patchClass.keySet())
      if (pkgs.get(v).isEmpty())
        System.out.println("universal " + (kept.contains(v) ? "KEPT(dep) " : "dropped ")
            + pname.get(v) + " in " + patchClass.get(v));
  }
}
'''

def apply_allowlist_filter(out_entries, patch_classes, tools,
                           patch_class_sources):
    """Drop non-allowlist patch classes + unreferenced extensions."""
    java = shutil.which("java") or "java"
    javac = shutil.which("javac") or "javac"
    src = os.path.join(WORK, "Filter.java")
    with open(src, "w") as f:
        f.write(FILTER_JAVA)
    run([javac, "-d", WORK, src])
    classes_jar = os.path.join(WORK, "classes.jar")
    with zipfile.ZipFile(classes_jar, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in out_entries.items():
            if name.endswith(".class") and not name.startswith("META-INF/versions/"):
                z.writestr(name, data)
            elif name == "settings-defaults.json":
                # HushFeed patch classes read this catalog from the bundle
                # classpath in <clinit>; without it they fail to load here
                # (in Morphe Manager the .mpp itself is the classpath).
                z.writestr(name, data)
    index_file = os.path.join(WORK, "index-in.txt")
    with open(index_file, "w") as f:
        f.write("\n".join(sorted(patch_classes)))
    allow_file = os.path.join(WORK, "allow.txt")
    with open(allow_file, "w") as f:
        f.write("\n".join(sorted(ALLOWLIST_PACKAGES)))
    deny_file = os.path.join(WORK, "deny.txt")
    with open(deny_file, "w") as f:
        f.write("\n".join(f"{n}\t{p}" for n, p in sorted(DENY_PATCHES)))
    keep_file = os.path.join(WORK, "keep-classes.txt")
    source_file = os.path.join(WORK, "class-source.tsv")
    with open(source_file, "w") as f:
        for cls in sorted(patch_classes):
            f.write(f"{cls}\t{patch_class_sources.get(cls, '')}\n")
    restricted_file = os.path.join(WORK, "restricted.tsv")
    with open(restricted_file, "w") as f:
        for repo, pkgs in sorted(RESTRICTED_SOURCES.items()):
            for pkg in sorted(pkgs):
                f.write(f"{repo}\t{pkg}\n")
    cp = ":".join([WORK, tools["patcher.jar"], tools["kotlin-stdlib.jar"],
                   tools["annotations.jar"], tools["dexlib2.jar"],
                   tools["guava.jar"], tools["smali.jar"]])
    run([java, "-cp", cp, "Filter", classes_jar, index_file, allow_file,
         deny_file, keep_file, os.path.join(WORK, "patch-inventory.tsv"),
         source_file, restricted_file])
    with open(keep_file) as f:
        keep = {line.strip() for line in f if line.strip()}
    dropped = patch_classes - keep
    print(f"allowlist filter: {len(patch_classes)} patch classes -> "
          f"{len(keep)} kept, {len(dropped)} dropped")
    # Drop dropped holder classes and their inner classes, unless a
    # surviving class still references them (shared fingerprint/helper
    # living in a dropped holder); restored classes stay out of the
    # index, so their patches are not selectable.
    drop_entries = set()
    for cls in dropped:
        internal = cls.replace(".", "/")
        for name in out_entries:
            if name == internal + ".class" or name.startswith(internal + "$"):
                drop_entries.add(name)
    restored = set()
    changed = True
    while changed:
        changed = False
        survivors = [data for name, data in out_entries.items()
                     if name.endswith(".class")
                     and name not in drop_entries]
        for name in sorted(drop_entries - restored):
            internal = name[:-6].encode()
            if any(internal in data for data in survivors):
                restored.add(name)
                changed = True
    drop_entries -= restored
    for name in drop_entries:
        del out_entries[name]
    print(f"dropped {len(drop_entries)} class entries, "
          f"restored {len(restored)} referenced helpers")
    # Drop extensions no surviving entry references any more.
    referenced = set()
    for data in out_entries.values():
        for ref in re.findall(rb"extensions/[A-Za-z0-9_./-]+\.mpe", data):
            referenced.add(ref.decode())
    # Bare-name loaders build "extensions/<name>.mpe" from a plain string
    # constant ("shared-piko", "instagram", "newx", "twitter", Morphe's
    # "youtube"/"music"/...), so the literal-path scan above never sees
    # them. BOS 1.0.42/1.0.43 shipped without all four piko extensions
    # for exactly this reason: X patching died on
    # Extension "extensions/shared-piko.mpe" not found, Instagram
    # "Add settings" the same. An extension whose stem is a string
    # constant in a surviving class counts as referenced.
    string_consts = set()
    for name, data in out_entries.items():
        if name.endswith(".class"):
            string_consts |= class_string_constants(data)
    for name in out_entries:
        if name.endswith(".mpe"):
            stem = name.rsplit("/", 1)[-1][:-4]
            if stem in string_consts:
                referenced.add(name)
    # BOS 1.0.1: the Morphe shared-extension loader builds the path from a
    # bare name ("youtube", "shared-youtube", "music", "reddit", "shared"),
    # so no entry contains the literal extensions/<name>.mpe string and the
    # reference scan above dropped them. Without these the patched YouTube /
    # Music / Reddit apps get no extension code at all (glass bar, Telegram
    # style, header fade, dump). Keep them explicitly.
    keep_ext = {"extensions/youtube.mpe", "extensions/shared-youtube.mpe",
                "extensions/music.mpe", "extensions/reddit.mpe",
                "extensions/shared.mpe",
                # piko bare-name loaders (see above); asserting presence
                # here fails the build instead of shipping broken X/IG.
                "extensions/shared-piko.mpe", "extensions/instagram.mpe",
                "extensions/newx.mpe", "extensions/twitter.mpe"}
    missing_keep = keep_ext - set(out_entries)
    if missing_keep:
        raise SystemExit(f"bare-name extensions missing before allowlist: {sorted(missing_keep)}")
    dead_ext = [name for name in out_entries
                if name.endswith(".mpe") and name not in referenced
                and name not in keep_ext]
    for name in dead_ext:
        del out_entries[name]
    print(f"dropped {len(dead_ext)} unreferenced extensions: "
          f"{sorted(dead_ext)[:20]}")
    return keep


TOKEN = os.environ.get("GH_TOKEN", "")
WORK = os.environ.get("MERGE_WORK", "merge-work")

TOOLS = {
    "asm.jar": "https://repo.maven.apache.org/maven2/org/ow2/asm/asm/9.8/asm-9.8.jar",
    "asm-tree.jar": "https://repo.maven.apache.org/maven2/org/ow2/asm/asm-tree/9.8/asm-tree-9.8.jar",
    "r8.jar": "https://dl.google.com/dl/android/maven2/com/android/tools/r8/8.13.19/r8-8.13.19.jar",
    "patcher.jar": "https://repo.maven.apache.org/maven2/io/github/morpheapp/morphe-patcher/2.9.0/morphe-patcher-2.9.0.jar",
    "kotlin-stdlib.jar": "https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/kotlin-stdlib/2.4.21/kotlin-stdlib-2.4.21.jar",
    "annotations.jar": "https://repo.maven.apache.org/maven2/org/jetbrains/annotations/13.0/annotations-13.0.jar",
    "dexlib2.jar": "https://dl.google.com/dl/android/maven2/com/android/tools/smali/smali-dexlib2/3.0.9/smali-dexlib2-3.0.9.jar",
    "guava.jar": "https://repo.maven.apache.org/maven2/com/google/guava/guava/33.5.0-jre/guava-33.5.0-jre.jar",
    "smali.jar": "https://jitpack.io/com/github/MorpheApp/smali/smali/a68ae1212f/smali-a68ae1212f.jar",
}
ANDROID_PLATFORM = "https://dl.google.com/android/repository/platform-35_r02.zip"

MERGE_CLASS_JAVA = r'''
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import java.nio.file.*;
import java.util.*;
public class MergeClass {
  public static void main(String[] a) throws Exception {
    for (String line : Files.readAllLines(Path.of(a[0]))) {
      if (line.isBlank()) continue;
      String[] p = line.split("\t");
      ClassNode base = read(p[0]), other = read(p[1]);
      System.out.println("merging " + base.name);
      mergeInto(base, other);
      ClassWriter cw = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS) {
        @Override protected String getCommonSuperClass(String t1, String t2) {
          try { return super.getCommonSuperClass(t1, t2); }
          catch (Throwable e) { return "java/lang/Object"; }
        }
      };
      base.accept(cw);
      Files.createDirectories(Path.of(p[2]).getParent());
      Files.write(Path.of(p[2]), cw.toByteArray());
    }
  }
  static void mergeInto(ClassNode base, ClassNode other) {
    Set<String> fields = new HashSet<>(), methods = new HashSet<>();
    for (FieldNode f : base.fields) fields.add(f.name + f.desc);
    for (MethodNode m : base.methods) methods.add(m.name + m.desc);
    for (FieldNode f : other.fields) if (fields.add(f.name + f.desc)) base.fields.add(f);
    MethodNode baseClinit = null;
    for (MethodNode m : base.methods) if (m.name.equals("<clinit>")) baseClinit = m;
    for (MethodNode m : other.methods) {
      if (!m.name.equals("<clinit>")) {
        if (methods.add(m.name + m.desc)) base.methods.add(m);
        continue;
      }
      if (baseClinit == null) { base.methods.add(m); baseClinit = m; continue; }
      InsnList ins = new InsnList();
      Map<LabelNode, LabelNode> labelMap = new HashMap<>();
      List<AbstractInsnNode> nodes = new ArrayList<>();
      for (AbstractInsnNode n : m.instructions) {
        nodes.add(n);
        if (n instanceof LabelNode ln) labelMap.put(ln, new LabelNode());
      }
      for (int i = 0; i < nodes.size(); i++) {
        AbstractInsnNode n = nodes.get(i);
        if (n.getOpcode() == Opcodes.RETURN && i == nodes.size() - 1) continue;
        if (n instanceof LineNumberNode || n instanceof FrameNode) continue;
        if (n instanceof FieldInsnNode f && f.getOpcode() == Opcodes.PUTSTATIC
            && f.name.equals("INSTANCE") && f.owner.equals(base.name)) {
          for (int k = 0; k < 3; k++) {
            AbstractInsnNode last = ins.getLast();
            if (last == null) break;
            ins.remove(last);
            if (last.getOpcode() == Opcodes.NEW) break;
          }
          continue;
        }
        if (n instanceof LabelNode ln) ins.add(labelMap.computeIfAbsent(ln, k -> new LabelNode()));
        else ins.add(n.clone(labelMap));
      }
      AbstractInsnNode ret = baseClinit.instructions.getLast();
      while (ret != null && ret.getOpcode() != Opcodes.RETURN) ret = ret.getPrevious();
      if (ret == null) baseClinit.instructions.add(ins);
      else baseClinit.instructions.insertBefore(ret, ins);
      if (m.tryCatchBlocks != null) {
        for (TryCatchBlockNode t : m.tryCatchBlocks) {
          baseClinit.tryCatchBlocks.add(new TryCatchBlockNode(
              labelMap.computeIfAbsent(t.start, k -> new LabelNode()),
              labelMap.computeIfAbsent(t.end, k -> new LabelNode()),
              labelMap.computeIfAbsent(t.handler, k -> new LabelNode()),
              t.type));
        }
      }
    }
    for (String itf : other.interfaces) if (!base.interfaces.contains(itf)) base.interfaces.add(itf);
  }
  static ClassNode read(String p) throws Exception {
    ClassNode cn = new ClassNode();
    new ClassReader(Files.readAllBytes(Path.of(p))).accept(cn, 0);
    return cn;
  }
}
'''

LOAD_JAVA = r'''
import java.io.*;
import java.net.*;
import java.util.*;
import java.util.jar.*;
import java.lang.reflect.*;
public class Load {
  public static void main(String[] a) throws Exception {
    File f = new File(a[0]);
    List<String> names = new ArrayList<>();
    try (JarFile j = new JarFile(f)) {
      JarEntry e = j.getJarEntry("META-INF/morphe/patch-classes");
      try (BufferedReader r = new BufferedReader(new InputStreamReader(j.getInputStream(e)))) {
        String l; while ((l = r.readLine()) != null) { l = l.trim();
          if (!l.isEmpty() && !l.contains("=")) names.add(l); }
      }
    }
    URLClassLoader cl = new URLClassLoader(new URL[]{f.toURI().toURL()}, Load.class.getClassLoader());
    Class<?> patchCls = Class.forName("app.morphe.patcher.patch.Patch", true, Load.class.getClassLoader());
    int ok = 0, patches = 0, fail = 0;
    for (String n : new LinkedHashSet<>(names)) {
      try {
        Class<?> c = cl.loadClass(n);
        for (Field fld : c.getFields())
          if (patchCls.isAssignableFrom(fld.getType()) && Modifier.isStatic(fld.getModifiers()))
            if (fld.get(null) != null) patches++;
        for (Method m : c.getMethods())
          if (patchCls.isAssignableFrom(m.getReturnType()) && m.getParameterCount() == 0
              && Modifier.isStatic(m.getModifiers()))
            if (m.invoke(null) != null) patches++;
        ok++;
      } catch (Throwable t) {
        fail++;
        Throwable cause = (t instanceof InvocationTargetException && t.getCause() != null) ? t.getCause() : t;
        System.out.println("FAIL " + n + " -> " + cause);
      }
    }
    System.out.println("load-test ok=" + ok + " patches=" + patches + " fail=" + fail);
    if (fail > 0 || patches == 0) System.exit(1);
  }
}
'''

REFCHECK_JAVA = r'''
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
public class RefCheck {
  static class Info { Set<String> methods=new HashSet<>(), fields=new HashSet<>();
    String sup; List<String> itfs=new ArrayList<>(); }
  public static void main(String[] a) throws Exception {
    Set<String> differing = new HashSet<>(Files.readAllLines(Path.of(a[0])));
    Map<String,Info> merged = new HashMap<>();
    List<ClassNode> surviving = new ArrayList<>();
    for (int i = 1; i < a.length; i++) {
      boolean lib = i > 1;
      try (ZipFile z = new ZipFile(a[i])) {
        var en = z.entries();
        while (en.hasMoreElements()) { var e = en.nextElement();
          if (!e.getName().endsWith(".class")) continue;
          ClassNode cn = new ClassNode();
          try { new ClassReader(z.getInputStream(e).readAllBytes())
              .accept(cn, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES); }
          catch (Throwable t) { continue; }
          if (!lib) surviving.add(cn);
          merged.computeIfAbsent(cn.name, k -> {
            Info inf = new Info(); inf.sup = cn.superName; inf.itfs = cn.interfaces;
            for (MethodNode m : cn.methods) inf.methods.add(m.name + m.desc);
            for (FieldNode f : cn.fields) inf.fields.add(f.name + f.desc);
            return inf; });
        }
      }
    }
    Map<String,String> missing = new TreeMap<>();
    for (ClassNode cn : surviving) {
      for (MethodNode m : cn.methods) { if (m.instructions == null) continue;
        for (AbstractInsnNode ins : m.instructions) {
          String owner = null, key = null, kind = null;
          if (ins instanceof MethodInsnNode mi) { owner = mi.owner; key = mi.name + mi.desc; kind = "method"; }
          else if (ins instanceof FieldInsnNode fi) { owner = fi.owner; key = fi.name + fi.desc; kind = "field"; }
          else continue;
          if (!differing.contains(owner)) continue;
          if (resolve(merged, owner, key, kind)) continue;
          missing.putIfAbsent(owner + " " + kind + " " + key, cn.name);
        }
      }
    }
    missing.forEach((k, v) -> System.out.println("MISSING " + k + " <- " + v));
    System.out.println("reference-check missing=" + missing.size());
    if (!missing.isEmpty()) System.exit(1);
  }
  static boolean resolve(Map<String,Info> merged, String owner, String key, String kind) {
    Set<String> seen = new HashSet<>(); Deque<String> q = new ArrayDeque<>(List.of(owner));
    while (!q.isEmpty()) { String c = q.poll(); if (!seen.add(c)) continue;
      Info i = merged.get(c); if (i == null) continue;
      if (kind.equals("method") ? i.methods.contains(key) : i.fields.contains(key)) return true;
      if (i.sup != null) q.add(i.sup); q.addAll(i.itfs);
    }
    return false;
  }
}
'''

def get(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "BOS-patches-all"}
    if TOKEN and "github" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception:
            if attempt == 3:
                break
            time.sleep(2 * (attempt + 1))
    # Fallback: curl handles some proxies better than urllib.
    cmd = ["curl", "-fsSL", "--retry", "3", url]
    if TOKEN and "github" in url:
        cmd += ["-H", f"Authorization: Bearer {TOKEN}"]
    return subprocess.run(cmd, check=True, capture_output=True).stdout

def patch_packages(p):
    """Package names from either patches-list format: compatiblePackages
    as a list of objects/strings (most sources) or as a dict of
    package -> versions plus a compatibility list (HushFeed)."""
    pkgs = []
    cp = p.get("compatiblePackages")
    if isinstance(cp, dict):
        pkgs += list(cp.keys())
    elif isinstance(cp, list):
        pkgs += [c["packageName"] if isinstance(c, dict) else c for c in cp]
    for c in p.get("compatibility") or []:
        if isinstance(c, dict) and c.get("packageName") not in pkgs:
            pkgs.append(c["packageName"])
    return pkgs

def latest(repo):
    if repo in EXTERNAL_SOURCES:
        ext = EXTERNAL_SOURCES[repo]
        return ext["tag"], ext["mpp_url"], ext["list_url"]
    pinned = PINNED_RELEASES.get(repo)
    url = (f"https://api.github.com/repos/{OWNER}/{repo}/releases/tags/{pinned}"
           if pinned else
           f"https://api.github.com/repos/{OWNER}/{repo}/releases/latest")
    rel = json.loads(get(url))
    if pinned and rel["tag_name"] != pinned:
        raise SystemExit(f"{repo}: pinned {pinned}, got {rel['tag_name']}")
    assets = {a["name"]: a["browser_download_url"] for a in rel["assets"]}
    mpp = next(u for n, u in assets.items() if n.endswith(".mpp"))
    # Some forks (BOS-spicetify) publish patches-list.json only on main,
    # not as a release asset; fall back to the raw file so their patches
    # are not silently missing from the merged list.
    list_url = assets.get("patches-list.json") or \
        f"https://raw.githubusercontent.com/{OWNER}/{repo}/main/patches-list.json"
    return rel["tag_name"], mpp, list_url

def merge_strings(blobs):
    root = ET.Element("resources"); seen = set()
    for b in blobs:
        for el in ET.fromstring(b):
            name = el.get("name")
            if name and name not in seen:
                seen.add(name); root.append(el)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)

def patch_holder_classes(z):
    """Classes declaring a field of a Patch type, from .class field tables."""
    holders = set()
    for name in z.namelist():
        if not name.endswith(".class"):
            continue
        data = z.read(name)
        if data[:4] != b"\xca\xfe\xba\xbe":
            continue
        try:
            pos = 8
            cp_count = struct.unpack_from(">H", data, pos)[0]; pos += 2
            cp = [None] * cp_count
            i = 1
            while i < cp_count:
                tag = data[pos]; pos += 1
                if tag == 1:
                    ln = struct.unpack_from(">H", data, pos)[0]; pos += 2
                    cp[i] = data[pos:pos + ln].decode("utf-8", "replace"); pos += ln
                elif tag in (7, 8, 16, 19, 20):
                    cp[i] = (tag, struct.unpack_from(">H", data, pos)[0]); pos += 2
                elif tag in (9, 10, 11, 12, 17, 18):
                    pos += 4
                elif tag in (3, 4):
                    pos += 4
                elif tag in (5, 6):
                    pos += 8; i += 1
                elif tag == 15:
                    pos += 3
                else:
                    raise ValueError(tag)
                i += 1
            pos += 6
            ic = struct.unpack_from(">H", data, pos)[0]; pos += 2 + 2 * ic
            fc = struct.unpack_from(">H", data, pos)[0]; pos += 2
            for _ in range(fc):
                _fa, _fn, fd, ac = struct.unpack_from(">HHHH", data, pos); pos += 8
                desc = cp[fd] if isinstance(cp[fd], str) else ""
                if desc.startswith("Lapp/morphe/patcher/patch/") and "Patch;" in desc:
                    holders.add(name[:-6].replace("/", "."))
                for _ in range(ac):
                    pos += 2
                    ln = struct.unpack_from(">I", data, pos)[0]; pos += 4 + ln
        except Exception:
            continue
    return holders

def manifest_bytes(version):
    attrs = [
        ("Manifest-Version", "1.0"),
        ("Name", "BOS All Patches"),
        ("Description", "BOS clean all-in-one bundle (allowlist): "
                        "Morphe, hxreborn, HushFacebook, Piko, bearinmind, "
                        "PixelBoard, Fakh, VK Zen, Brave, Komoot, Amazon, "
                        "Lyfta, Booking, Symfonium, HushFeed TikTok, "
                        "Dutch 9292/bol"),
        ("Version", version),
        ("Timestamp", str(int(time.time() * 1000))),
        ("Source", f"https://github.com/{OWNER}/BOS-patches-all"),
        ("Author", "BOS"),
        ("Contact", f"https://github.com/{OWNER}/BOS-patches-all/issues"),
        ("Website", f"https://github.com/{OWNER}/BOS-patches-all"),
        ("License", "GNU General Public License v3.0"),
        ("Patcher-Version", "2.9.0"),
    ]
    lines = []
    for key, value in attrs:
        line = f"{key}: {value}"
        while len(line.encode()) > 72:
            cut = 72
            while len(line[:cut].encode()) > 72:
                cut -= 1
            lines.append(line[:cut])
            line = " " + line[cut:]
        lines.append(line)
    return ("\r\n".join(lines) + "\r\n\r\n").encode()

def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)

def fetch_tools():
    os.makedirs(WORK, exist_ok=True)
    paths = {}
    for name, url in TOOLS.items():
        path = os.path.join(WORK, name)
        if not os.path.exists(path):
            with open(path, "wb") as f:
                f.write(get(url))
        paths[name] = path
    android_jar = os.path.join(WORK, "android.jar")
    if not os.path.exists(android_jar):
        platform_zip = os.path.join(WORK, "platform.zip")
        with open(platform_zip, "wb") as f:
            f.write(get(ANDROID_PLATFORM))
        with zipfile.ZipFile(platform_zip) as z:
            entry = next(n for n in z.namelist() if n.endswith("/android.jar"))
            with open(android_jar, "wb") as f:
                f.write(z.read(entry))
        os.remove(platform_zip)
    paths["android.jar"] = android_jar
    return paths

def union_merge_classes(out_entries, dup_classes, tools):
    """dup_classes: name -> list of (repo, differing later version bytes)."""
    if not dup_classes:
        return
    java = shutil.which("java") or "java"
    javac = shutil.which("javac") or "javac"
    src = os.path.join(WORK, "MergeClass.java")
    with open(src, "w") as f:
        f.write(MERGE_CLASS_JAVA)
    run([javac, "-cp", f"{tools['asm.jar']}:{tools['asm-tree.jar']}", "-d", WORK, src])
    lines = []
    for name, laters in dup_classes.items():
        if name == "app/morphe/patches/shared/compat/AppCompatibilities.class":
            # <clinit> bodies are concatenated, so the last source wins
            # each static Compatibility field. BOS-amazon-patches
            # (De-Vanced, Amazon-only in this bundle) defines
            # GOOGLE_PHOTOS 7.92/7.80 and must not overwrite the shipped
            # kasimeka Photos set (8.3/8.4) from BOS-busuu-patches.
            laters = sorted(laters,
                            key=lambda rd: rd[0] == "BOS-busuu-patches")
            print("AppCompatibilities clinit order:",
                  [repo for repo, _ in laters])
        base = os.path.join(WORK, "cls", f"{name}.base0")
        os.makedirs(os.path.dirname(base), exist_ok=True)
        with open(base, "wb") as f: f.write(out_entries[name])
        for step, (_repo, other) in enumerate(laters):
            oth = os.path.join(WORK, "cls", f"{name}.other{step}")
            out = os.path.join(WORK, "cls", f"{name}.merged{step}")
            with open(oth, "wb") as f: f.write(other)
            lines.append(f"{base}\t{oth}\t{out}")
            base = out
        dup_classes[name] = ("FILE", base)
    batch = os.path.join(WORK, "batch.tsv")
    with open(batch, "w") as f:
        f.write("\n".join(lines))
    run([java, "-cp", f"{WORK}:{tools['asm.jar']}:{tools['asm-tree.jar']}",
         "MergeClass", batch])
    for name, current in dup_classes.items():
        with open(current[1], "rb") as f:
            out_entries[name] = f.read()
    print(f"union-merged {len(lines)} differing duplicate classes")

def rebuild_dex(out_entries, tools):
    java = shutil.which("java") or "java"
    classes_jar = os.path.join(WORK, "classes.jar")
    with zipfile.ZipFile(classes_jar, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in out_entries.items():
            if name.endswith(".class") and not name.startswith("META-INF/versions/"):
                z.writestr(name, data)
    dex_dir = os.path.join(WORK, "dexout")
    shutil.rmtree(dex_dir, ignore_errors=True)
    os.makedirs(dex_dir)
    run([java, "-cp", tools["r8.jar"], "com.android.tools.r8.D8",
         "--release", "--min-api", "26",
         "--lib", tools["android.jar"],
         "--lib", tools["kotlin-stdlib.jar"],
         "--lib", tools["patcher.jar"],
         "--classpath", tools["dexlib2.jar"],
         "--classpath", tools["guava.jar"],
         "--output", dex_dir, classes_jar])
    for name in [n for n in out_entries if re.fullmatch(r"classes\d*\.dex", n)]:
        del out_entries[name]
    dex_files = sorted(os.listdir(dex_dir))
    for name in dex_files:
        with open(os.path.join(dex_dir, name), "rb") as f:
            out_entries[name] = f.read()
    print("rebuilt dex:", dex_files)
    return len(dex_files)

def reference_check(differing, tools):
    """Fail if a surviving class references a member that the merged
    version of a differing duplicate class does not have (the
    BytecodeUtilsKt.superclassChain bug). Only differing classes are
    checked, so JDK/Enum/interface refs cannot false-positive."""
    java = shutil.which("java") or "java"
    javac = shutil.which("javac") or "javac"
    src = os.path.join(WORK, "RefCheck.java")
    with open(src, "w") as f:
        f.write(REFCHECK_JAVA)
    run([javac, "-cp", f"{tools['asm.jar']}:{tools['asm-tree.jar']}", "-d", WORK, src])
    diff_file = os.path.join(WORK, "differing.txt")
    with open(diff_file, "w") as f:
        f.write("\n".join(sorted(differing)))
    run([java, "-cp", f"{WORK}:{tools['asm.jar']}:{tools['asm-tree.jar']}",
         "RefCheck", diff_file, os.path.join(WORK, "classes.jar"),
         tools["android.jar"], tools["patcher.jar"], tools["kotlin-stdlib.jar"],
         tools["dexlib2.jar"], tools["guava.jar"], tools["smali.jar"]])

def load_test(mpp_name, tools):
    java = shutil.which("java") or "java"
    javac = shutil.which("javac") or "javac"
    src = os.path.join(WORK, "Load.java")
    with open(src, "w") as f:
        f.write(LOAD_JAVA)
    run([javac, "-d", WORK, src])
    cp = ":".join([WORK, tools["patcher.jar"], tools["kotlin-stdlib.jar"],
                   tools["annotations.jar"], tools["dexlib2.jar"],
                   tools["guava.jar"], tools["smali.jar"]])
    run([java, "-cp", cp, "Load", mpp_name])

def rewrite_class_strings(data, mapping):
    """Replace CONSTANT_String values in a .class file. Only Utf8
    entries referenced by a String constant are touched, so field or
    method names that happen to match are left alone. Fails loudly if
    nothing matched: a silent no-op would ship the broken bundle."""
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("not a class file")
    pos = 8
    cp_count = struct.unpack_from(">H", data, pos)[0]; pos += 2
    entries = []  # (index, tag, start, end, utf8 value or string ref)
    i = 1
    while i < cp_count:
        start = pos
        tag = data[pos]; pos += 1
        value = None
        if tag == 1:
            ln = struct.unpack_from(">H", data, pos)[0]; pos += 2
            value = data[pos:pos + ln].decode("utf-8", "replace"); pos += ln
        elif tag in (7, 8, 16, 19, 20):
            value = struct.unpack_from(">H", data, pos)[0]; pos += 2
        elif tag in (9, 10, 11, 12, 17, 18):
            pos += 4
        elif tag in (3, 4):
            pos += 4
        elif tag in (5, 6):
            pos += 8; i += 1
        elif tag == 15:
            pos += 3
        else:
            raise ValueError(f"bad constant pool tag {tag}")
        entries.append((i, tag, start, pos, value))
        i += 1
    utf8 = {idx: val for idx, tag, _s, _e, val in entries if tag == 1}
    if callable(mapping):
        targets = {ref for _idx, tag, _s, _e, ref in entries
                   if tag == 8 and utf8.get(ref) is not None
                   and mapping(utf8[ref]) != utf8[ref]}
        if not targets:
            return data
    else:
        targets = {ref for _idx, tag, _s, _e, ref in entries
                   if tag == 8 and utf8.get(ref) in mapping}
        if not targets:
            raise ValueError(f"no string constant matched {sorted(mapping)}")
    out = bytearray(data[:entries[0][2]])
    for idx, tag, start, end, val in entries:
        if idx in targets:
            new_val = mapping(utf8[idx]) if callable(mapping) else mapping[utf8[idx]]
            encoded = new_val.encode()
            out += b"\x01" + struct.pack(">H", len(encoded)) + encoded
        else:
            out += data[start:end]
    out += data[pos:]
    return bytes(out)

def class_string_constants(data):
    """CONSTANT_String values of a .class file (empty set if unparsable)."""
    if data[:4] != b"\xca\xfe\xba\xbe":
        return set()
    try:
        pos = 8
        cp_count = struct.unpack_from(">H", data, pos)[0]; pos += 2
        utf8, string_refs, i = {}, [], 1
        while i < cp_count:
            tag = data[pos]; pos += 1
            if tag == 1:
                ln = struct.unpack_from(">H", data, pos)[0]; pos += 2
                utf8[i] = data[pos:pos + ln].decode("utf-8", "replace")
                pos += ln
            elif tag in (7, 16, 19, 20):
                pos += 2
            elif tag == 8:
                string_refs.append(struct.unpack_from(">H", data, pos)[0])
                pos += 2
            elif tag in (9, 10, 11, 12, 17, 18, 3, 4):
                pos += 4
            elif tag in (5, 6):
                pos += 8; i += 1
            elif tag == 15:
                pos += 3
            else:
                return set()
            i += 1
        return {utf8[r] for r in string_refs if r in utf8}
    except Exception:
        return set()

# Extension stems loaded by bare name (path built at runtime as
# "extensions/<stem>.mpe"); validate_extension_refs fails the build if
# a surviving class names one but the entry is not shipped. This is
# the check whose absence let 1.0.42/1.0.43 ship without piko's
# shared-piko/instagram/newx/twitter extensions.
BARE_NAME_EXTENSIONS = {
    "shared-piko", "instagram", "newx", "twitter",
    "youtube", "shared-youtube", "music", "reddit", "shared",
    "shared-hushfacebook", "shared-hushfeed",
}

def validate_extension_refs(out_entries):
    """Every extensions/*.mpe named by a patch class must ship.

    The v1.0.5 LinkedIn crash: Fakh patch classes named
    extensions/extension.mpe, which first-wins had filled with
    bearinmind's Maps extension, so the patched app died at launch
    on missing app.fakh.extension classes. Renames are rewritten in
    STRING_REWRITES; this check fails the build if any loader string
    still points at an entry that is not in the bundle, and pins the
    LinkedIn settings/hosted-screens classes inside extension-fakh.
    """
    missing = set()
    string_consts = set()
    for name, data in out_entries.items():
        if not name.endswith(".class"):
            continue
        for ref in re.findall(rb"extensions/[A-Za-z0-9_./-]+\.mpe", data):
            if ref.decode() not in out_entries:
                missing.add(ref.decode())
        string_consts |= class_string_constants(data)
    for stem in BARE_NAME_EXTENSIONS & string_consts:
        if f"extensions/{stem}.mpe" not in out_entries:
            missing.add(f"extensions/{stem}.mpe (bare-name loader)")
    if missing:
        raise SystemExit(f"patch classes reference missing extensions: "
                         f"{sorted(missing)}")
    fakh = out_entries.get("extensions/extension-fakh.mpe", b"")
    for cls in (b"Lapp/fakh/extension/linkedin/Settings;",
                b"Lapp/fakh/extension/shared/HostedScreens;"):
        if cls not in fakh:
            raise SystemExit(f"extension-fakh.mpe missing {cls.decode()}")

def main():
    out_entries = {}
    entry_sources = {}
    class_hashes = {}
    dup_classes = {}
    differing = set()
    shared_strings = []
    patches, versions = [], {}
    patch_classes, max_class_version = set(), 0
    patch_class_sources = {}
    os.makedirs(WORK, exist_ok=True)
    for repo in SOURCES:
        tag, mpp_url, list_url = latest(repo)
        versions[repo] = tag
        path = os.path.join(WORK, f"{repo}.mpp")
        blob = get(mpp_url)
        if repo in EXTERNAL_SOURCES:
            digest = hashlib.sha256(blob).hexdigest()
            if digest != EXTERNAL_SOURCES[repo]["sha256"]:
                raise SystemExit(f"{repo}: sha256 {digest} != pinned "
                                 f"{EXTERNAL_SOURCES[repo]['sha256']}")
            print(repo, "sha256 pinned ok")
        with open(path, "wb") as f:
            f.write(blob)
        if list_url:
            for p in json.loads(get(list_url)).get("patches", []):
                if repo in RESTRICTED_SOURCES:
                    pkgs = patch_packages(p)
                    if not pkgs or not set(pkgs) <= RESTRICTED_SOURCES[repo]:
                        continue
                p["_bos_source"] = repo
                patches.append(p)
        with zipfile.ZipFile(path) as z:
            if "META-INF/morphe/patch-classes" in z.namelist():
                for line in z.read("META-INF/morphe/patch-classes").decode().splitlines():
                    if line.startswith("max-class-file-version="):
                        max_class_version = max(max_class_version, int(line.split("=")[1]))
                    elif line.strip() and not line.startswith("version="):
                        patch_classes.add(line.strip())
                        patch_class_sources.setdefault(line.strip(), repo)
            else:
                for cls in patch_holder_classes(z):
                    prefixes = CLASS_PREFIX_SOURCES.get(repo)
                    if prefixes and not cls.replace(".", "/").startswith(prefixes):
                        continue
                    patch_classes.add(cls)
                    patch_class_sources.setdefault(cls, repo)
            for name in z.namelist():
                if name.endswith("/"):
                    continue
                if name in ("META-INF/morphe/patch-classes", "META-INF/MANIFEST.MF",
                            "META-INF/INDEX.LIST", "patches-list.json",
                            "patches-bundle.json"):
                    continue
                if re.match(r"META-INF/.*\.(SF|RSA|EC|DSA)$", name):
                    continue
                if re.fullmatch(r"classes\d*\.dex", name):
                    continue  # dex rebuilt from merged classes below
                if repo in CLASS_ONLY_SOURCES and not name.endswith(".class"):
                    continue  # other apps' resources/extensions (docstring)
                prefixes = CLASS_PREFIX_SOURCES.get(repo)
                if prefixes and name.endswith(".class") \
                        and not name.startswith(prefixes):
                    continue  # other Dutch apps' classes (see above)
                data = z.read(name)
                for old, new in EXTENSION_RENAMES.get(repo, []):
                    if name == old:
                        name = new
                        print(repo, "renamed extension to", name)
                rewrites = STRING_REWRITES.get(repo, {})
                rewrite = rewrites.get(name)
                if rewrite is None and "*" in rewrites and name.endswith(".class"):
                    if any(k.encode() in data for k in rewrites["*"]):
                        rewrite = rewrites["*"]
                if rewrite:
                    data = rewrite_class_strings(data, rewrite)
                    print(repo, "rewrote strings in", name, rewrite)
                # BOS branding of settings menus (see rename_branding).
                # Pinned rollback sources stay byte-identical (docstring).
                if repo in NO_BRANDING_SOURCES:
                    pass
                elif name.endswith(".class"):
                    data = rewrite_class_strings(data, rename_branding_string)
                elif name.startswith(("addresources/", "addresources-json/")) \
                        and name.endswith((".xml", ".json")):
                    data = rename_branding(
                        data.decode("utf-8", "replace")).encode()
                elif name.endswith(".mpe"):
                    data = rename_dex_titles(data)
                if name == "addresources/values/shared/strings.xml":
                    shared_strings.append(data)
                elif name.endswith(".class"):
                    h = hashlib.sha256(data).hexdigest()
                    if name not in out_entries:
                        out_entries[name] = data
                        class_hashes[name] = h
                    elif class_hashes[name] != h:
                        differing.add(name[:-6])
                        if name in UNION_MERGE:
                            dup_classes.setdefault(name, []).append((repo, data))
                elif name == "NOTICE":
                    # Attribution texts differ per source (piko v3.13.1
                    # vs hxreborn): concatenate unique copies with a
                    # source separator instead of first-wins or failing.
                    if name not in out_entries:
                        out_entries[name] = data
                        entry_sources[name] = repo
                    elif data not in out_entries[name]:
                        out_entries[name] += (
                            b"\n\n----- " + repo.encode() + b" -----\n\n"
                            + data)
                        print(repo, "NOTICE appended")
                elif name not in out_entries:
                    out_entries[name] = data
                    entry_sources[name] = repo
                elif out_entries[name] != data and not name.startswith("META-INF/"):
                    if name in ALLOWED_ENTRY_CONFLICTS:
                        print(repo, "differing", name, "kept",
                              entry_sources.get(name), "copy (allowed)")
                    else:
                        raise SystemExit(
                            f"differing non-class entry {name}: "
                            f"{entry_sources.get(name)} vs {repo}; rename one "
                            "copy in EXTENSION_RENAMES + STRING_REWRITES "
                            "instead of silent first-wins")
        print(repo, tag, "ok")
    if shared_strings:
        out_entries["addresources/values/shared/strings.xml"] = merge_strings(shared_strings)
    for repo, renames in EXTENSION_RENAMES.items():
        for _old, new in renames:
            if new not in out_entries:
                raise SystemExit(f"{repo}: renamed extension {new} missing")
    if "extensions/shared.mpe" not in out_entries:
        raise SystemExit("extensions/shared.mpe (Morphe) missing")
    tools = fetch_tools()
    union_merge_classes(out_entries, dup_classes, tools)
    patch_classes = apply_allowlist_filter(out_entries, patch_classes,
                                           tools, patch_class_sources)
    dex_count = rebuild_dex(out_entries, tools)
    reference_check(differing, tools)
    patch_classes = {c for c in patch_classes
                     if c.replace(".", "/") + ".class" in out_entries}
    out_entries["META-INF/morphe/patch-classes"] = (
        "version=1\n"
        f"max-class-file-version={max_class_version or 61}\n"
        + "\n".join(sorted(patch_classes)) + "\n").encode()
    if "patches-list.json" in out_entries or "patches-bundle.json" in out_entries:
        raise SystemExit("internal patches-list/bundle leaked into merged mpp")
    validate_extension_refs(out_entries)
    validate_no_branded_descriptors(out_entries)
    for name, data in out_entries.items():
        if name.endswith((".mpe", ".dex")):
            validate_dex(data, name)
    mpp_name = f"patches-{VERSION}.mpp"
    with zipfile.ZipFile(mpp_name, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest_bytes(VERSION))
        for name in sorted(out_entries):
            z.writestr(name, out_entries[name])
    load_test(mpp_name, tools)
    patch_pkgs = patch_packages
    filtered = []
    for p in patches:
        pkgs = patch_pkgs(p)
        if any((p.get("name"), pkg) in DENY_PATCHES for pkg in pkgs):
            continue
        if not set(pkgs) & ALLOWLIST_PACKAGES:
            continue
        # Normalize HushFeed format: "use" -> "default", trim
        # compatiblePackages (dict or list) and compatibility to allowlist.
        if "default" not in p and "use" in p:
            p["default"] = p.pop("use")
        cp = p.get("compatiblePackages")
        if isinstance(cp, dict):
            p["compatiblePackages"] = {k: v for k, v in cp.items()
                                       if k in ALLOWLIST_PACKAGES}
        elif isinstance(cp, list):
            p["compatiblePackages"] = [
                c for c in cp
                if (c["packageName"] if isinstance(c, dict) else c)
                in ALLOWLIST_PACKAGES]
        if isinstance(p.get("compatibility"), list):
            p["compatibility"] = [
                c for c in p["compatibility"]
                if not isinstance(c, dict)
                or c.get("packageName") in ALLOWLIST_PACKAGES]
        filtered.append(p)
    patches = filtered
    seen, uniq = set(), []
    for p in patches:
        key = (p.get("name"), json.dumps(p.get("compatiblePackages"), sort_keys=True))
        if key not in seen:
            seen.add(key)
            if p.pop("_bos_source", None) not in NO_BRANDING_SOURCES:
                for field in ("name", "description"):
                    if isinstance(p.get(field), str):
                        p[field] = rename_branding(p[field])
            uniq.append(p)
    final_pkgs = {pkg for p in uniq for pkg in patch_pkgs(p)}
    assert final_pkgs <= ALLOWLIST_PACKAGES, final_pkgs - ALLOWLIST_PACKAGES
    for banned in ("org.telegram.messenger", "org.telegram.messenger.web",
                   "org.telegram.plus", "com.reddit.frontpage"):
        assert banned not in final_pkgs, banned
    assert not any(p.get("name") == "Glass bottom bar" for p in uniq)
    for required in ("nl.negentwee", "com.bol.shop",
                     "com.zhiliaoapp.musically", "com.discord"):
        assert required in final_pkgs, f"{required} missing from patches-list"
    discord_patches = {p.get("name"): p.get("default") for p in uniq
                       if "com.discord" in patch_pkgs(p)}
    assert discord_patches == {
        "Disable analytics": True,
        "Disable crash reporting": True,
        "Disable telemetry and touch logging": True,
        "Disable advertising identifiers": True,
        "Disable install attribution": True,
        "Custom branding": False,
    }, discord_patches
    print(f"final patches-list: {len(uniq)} patches, "
          f"{len(final_pkgs)} packages")
    print("allowlist packages with no patches:",
          sorted(ALLOWLIST_PACKAGES - final_pkgs))
    anti = re.compile(r"telemetry|tracker|tracking|analytics|"
                      r"fingerprint", re.I)
    print("anti-tracker patches not default-on:",
          [(p.get("name"), patch_pkgs(p)) for p in uniq
           if anti.search(p.get("name") or "")
           and p.get("default") is False])
    with open("patches-list.json", "w") as f:
        json.dump({"version": VERSION, "patches": uniq}, f, indent=2)
    with open("versions.json", "w") as f:
        json.dump(versions, f, indent=2)
    print(mpp_name, os.path.getsize(mpp_name), "entries", len(out_entries) + 1,
          "patch-classes", len(patch_classes), "dex", dex_count,
          "patches", len(uniq), versions)

if __name__ == "__main__":
    main()
