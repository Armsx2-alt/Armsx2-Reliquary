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
