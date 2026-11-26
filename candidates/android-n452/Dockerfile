# Inert definition: no downloader, package manager, SDK operation or RUN step.
# rootfs.tar is emitted only by provision.stage() after complete input pinning.
FROM scratch
ARG SOURCE_DATE_EPOCH=0
ARG ANDROID_PAYLOAD_SHA256
ARG ANDROID_SEMANTICS_SHA256
LABEL com.kandev.android.payload=$ANDROID_PAYLOAD_SHA256 \
    com.kandev.android.semantics=$ANDROID_SEMANTICS_SHA256
ADD rootfs.tar /
ENV HOME=/scratch/home TMPDIR=/scratch/tmp LANG=C.UTF-8 PATH=/usr/bin:/bin \
    ANDROID_SDK_ROOT=/opt/android ANDROID_HOME=/opt/android \
    ANDROID_AVD_HOME=/scratch/avd ANDROID_USER_HOME=/scratch/android \
    ANDROID_EMULATOR_HOME=/scratch/android
USER 1000:1000
ENTRYPOINT ["/usr/bin/python3", "-I", "-B", "/opt/kandev/android/entrypoint.py"]
