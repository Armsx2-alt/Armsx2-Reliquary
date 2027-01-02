#include "DEV9/FFXIAddonTap.h"
#include <algorithm>
#include <jni.h>

extern "C" JNIEXPORT jintArray JNICALL
Java_com_armsx2_addon_FFXIAddonBridge_nativePollPartyAndTarget(JNIEnv* env, jobject /* this */) {
	const FFXIAddonState snap = FFXIAddonTap::Instance().GetStateSnapshot();

	jint buffer[38] = {0};
	for (int i = 0; i < 6; ++i) {
		const int base = i * 6;
		buffer[base + 0] = snap.party[i].active ? 1 : 0;
		buffer[base + 1] = static_cast<jint>(snap.party[i].hp);
		buffer[base + 2] = static_cast<jint>(snap.party[i].mp);
		buffer[base + 3] = static_cast<jint>(snap.party[i].tp);
		buffer[base + 4] = static_cast<jint>(snap.party[i].hpPercent);
		buffer[base + 5] = static_cast<jint>(snap.party[i].mpPercent);
	}
	buffer[36] = static_cast<jint>(snap.targetHpPercent);
	buffer[37] = static_cast<jint>(snap.targetDistance * 100.0f);

	jintArray result = env->NewIntArray(38);
	if (result != nullptr) {
		env->SetIntArrayRegion(result, 0, 38, buffer);
	}
	return result;
}

extern "C" JNIEXPORT void JNICALL
Java_com_armsx2_addon_FFXIAddonBridge_nativeConfigurePointers(
	JNIEnv* /* env */, jobject /* this */,
	jint partyPtr, jint entityArrayPtr, jint targetPtr) {
	FFXIAddressConfig cfg;
	cfg.partyStructPtr = static_cast<uint32_t>(partyPtr);
	cfg.entityArrayPtr = static_cast<uint32_t>(entityArrayPtr);
	cfg.targetStructPtr = static_cast<uint32_t>(targetPtr);
	FFXIAddonTap::Instance().SetAddressConfig(cfg);
}

extern "C" JNIEXPORT jboolean JNICALL
Java_com_armsx2_addon_FFXIAddonBridge_nativeRescanMemory(JNIEnv* /* env */, jobject /* this */) {
	return FFXIAddonTap::Instance().RescanPointers() ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT jint JNICALL
Java_com_armsx2_addon_FFXIAddonBridge_nativeScanTargetStep1(JNIEnv* /* env */, jobject /* this */) {
	return static_cast<jint>(FFXIAddonTap::Instance().ScanTargetStep1_NoTarget());
}

extern "C" JNIEXPORT jintArray JNICALL
Java_com_armsx2_addon_FFXIAddonBridge_nativeScanTargetStep2(JNIEnv* env, jobject /* this */) {
	const std::vector<uint32_t> matches = FFXIAddonTap::Instance().ScanTargetStep2_WithFullHpTarget();
	const jsize count = static_cast<jsize>(std::min<size_t>(matches.size(), 32));
	jintArray result = env->NewIntArray(count);
	if (result != nullptr && count > 0) {
		env->SetIntArrayRegion(result, 0, count, reinterpret_cast<const jint*>(matches.data()));
	}
	return result;
}

extern "C" JNIEXPORT jintArray JNICALL
Java_com_armsx2_addon_FFXIAddonBridge_nativeGetPointers(JNIEnv* env, jobject /* this */) {
	const FFXIAddressConfig cfg = FFXIAddonTap::Instance().GetAddressConfig();
	jint buf[3] = {
		static_cast<jint>(cfg.partyStructPtr),
		static_cast<jint>(cfg.entityArrayPtr),
		static_cast<jint>(cfg.targetStructPtr)
	};
	jintArray result = env->NewIntArray(3);
	if (result != nullptr) {
		env->SetIntArrayRegion(result, 0, 3, buf);
	}
	return result;
}

extern "C" JNIEXPORT jobjectArray JNICALL
Java_com_armsx2_addon_FFXIAddonBridge_nativePollPartyNames(JNIEnv* env, jobject /* this */) {
	const FFXIAddonState snap = FFXIAddonTap::Instance().GetStateSnapshot();
	jclass strCls = env->FindClass("java/lang/String");
	jobjectArray result = env->NewObjectArray(6, strCls, env->NewStringUTF(""));
	if (result != nullptr) {
		for (int i = 0; i < 6; ++i) {
			if (snap.party[i].active && !snap.party[i].name.empty()) {
				jstring jname = env->NewStringUTF(snap.party[i].name.c_str());
				if (jname != nullptr) {
					env->SetObjectArrayElement(result, i, jname);
					env->DeleteLocalRef(jname);
				}
			}
		}
	}
	return result;
}
