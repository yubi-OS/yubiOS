Name:           yubios-reseal-probe
Version:        1
Release:        1
Summary:        Data-only marker for the yubiOS reseal test
License:        MIT
BuildArch:      noarch

%description
A single marker in /usr for the disposable CI deployment.

%install
mkdir -p "%{buildroot}/usr/share/yubios-reseal-probe"
printf '%s\n' 'yubios-reseal-probe-1' > "%{buildroot}/usr/share/yubios-reseal-probe/marker"

%files
/usr/share/yubios-reseal-probe
