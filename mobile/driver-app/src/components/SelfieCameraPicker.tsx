import { Image } from 'expo-image';
import * as ImageManipulator from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import * as SecureStore from 'expo-secure-store';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';

import type { LicensePhoto } from '@/types/licensePhoto';

const MAX_SELFIE_BYTES = 5 * 1024 * 1024;
const PENDING_SELFIE_CAPTURE_KEY = 'driver_pending_selfie_capture';

interface SelfieCameraPickerProps {
  photo: LicensePhoto | null;
  onPhotoChange: (photo: LicensePhoto | null) => void;
  onConsentReset: () => void;
  required: boolean;
  hasSelfieOnFile?: boolean;
}

function base64ByteLength(value: string): number {
  const padding = value.endsWith('==') ? 2 : value.endsWith('=') ? 1 : 0;
  return Math.floor((value.length * 3) / 4) - padding;
}

export default function SelfieCameraPicker({
  photo,
  onPhotoChange,
  onConsentReset,
  required,
  hasSelfieOnFile,
}: SelfieCameraPickerProps) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const mounted = useRef(false);

  const processAsset = useCallback(async (asset: ImagePicker.ImagePickerAsset) => {
    setBusy(true);
    setError('');
    try {
      const targetWidth = Math.min(asset.width || 2000, 2000);
      const processed = await ImageManipulator.manipulateAsync(
        asset.uri,
        [{ resize: { width: targetWidth } }],
        { compress: 0.76, format: ImageManipulator.SaveFormat.JPEG, base64: true },
      );
      if (!processed.base64) {
        setError('Could not check the processed selfie size. Take it again and retry.');
        return;
      }
      if (base64ByteLength(processed.base64) > MAX_SELFIE_BYTES) {
        setError('Selfie too large. Take a photo that is 5 MiB or smaller.');
        return;
      }

      onPhotoChange({ uri: processed.uri, name: 'driver-selfie.jpg', type: 'image/jpeg' });
      onConsentReset();
    } catch {
      setError('Could not prepare that selfie. Take it again and retry.');
    } finally {
      if (mounted.current) setBusy(false);
    }
  }, [onConsentReset, onPhotoChange]);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        // The one-shot marker distinguishes a selfie launch from the license camera.
        if (await SecureStore.getItemAsync(PENDING_SELFIE_CAPTURE_KEY) !== 'true') return;
        const result = await ImagePicker.getPendingResultAsync();
        await SecureStore.deleteItemAsync(PENDING_SELFIE_CAPTURE_KEY);
        if (!active || !result || 'code' in result || result.canceled || !result.assets[0]) return;
        void processAsset(result.assets[0]);
      } catch {
        await SecureStore.deleteItemAsync(PENDING_SELFIE_CAPTURE_KEY).catch(() => undefined);
        if (active) setError('Could not recover the captured selfie. Take it again to continue.');
      }
    })();
    return () => {
      active = false;
    };
  }, [processAsset]);

  const takeSelfie = async () => {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const permission = await ImagePicker.requestCameraPermissionsAsync();
      if (!permission.granted) {
        Alert.alert(
          'Camera permission needed',
          permission.canAskAgain
            ? 'Allow camera access to take your selfie. Use the front camera; some phones may need you to switch to it.'
            : 'Camera access is disabled. Enable camera permission for this app in Settings, then try again.',
        );
        return;
      }
      await SecureStore.setItemAsync(PENDING_SELFIE_CAPTURE_KEY, 'true');
      const result = await ImagePicker.launchCameraAsync({
        mediaTypes: ['images'],
        quality: 1,
        cameraType: ImagePicker.CameraType.front,
        preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
      });
      await SecureStore.deleteItemAsync(PENDING_SELFIE_CAPTURE_KEY);
      if (result.canceled || !result.assets[0]) return;
      await processAsset(result.assets[0]);
    } catch {
      await SecureStore.deleteItemAsync(PENDING_SELFIE_CAPTURE_KEY).catch(() => undefined);
      setError('Could not take the selfie. Check camera access and try again.');
    } finally {
      if (mounted.current) setBusy(false);
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>Selfie {required ? '(required)' : '(optional)'}</Text>
      {hasSelfieOnFile && !photo ? (
        <Text style={styles.hint}>A selfie is already on file. Leave this blank to keep it.</Text>
      ) : null}
      {photo ? (
        <Image
          source={{ uri: photo.uri }}
          style={styles.preview}
          contentFit="contain"
          accessibilityLabel="Captured selfie preview"
        />
      ) : null}
      <View style={styles.actions}>
        <Pressable accessibilityRole="button" disabled={busy} onPress={() => void takeSelfie()} style={styles.button}>
          <Text style={styles.buttonText}>{busy ? 'Preparing selfie…' : photo ? 'Retake selfie' : 'Take selfie'}</Text>
        </Pressable>
        {photo ? (
          <Pressable
            accessibilityRole="button"
            disabled={busy}
            onPress={() => { onPhotoChange(null); onConsentReset(); setError(''); }}
            style={styles.removeButton}
          >
            <Text style={styles.removeText}>{hasSelfieOnFile ? 'Keep current selfie' : 'Remove'}</Text>
          </Pressable>
        ) : null}
      </View>
      <Text style={styles.hint}>Camera only. Use the front camera; some Android camera apps may need you to switch to it. JPEG, up to 5 MiB after processing.</Text>
      <Text style={styles.hint}>The consent above covers this selfie too.</Text>
      {error ? <Text accessibilityRole="alert" style={styles.error}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { marginTop: 16 },
  label: { marginBottom: 8, color: '#111111', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  preview: { width: '100%', height: 190, borderRadius: 8, backgroundColor: '#EEF3F7' },
  actions: { flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 10 },
  button: { minHeight: 42, justifyContent: 'center', paddingHorizontal: 14, borderRadius: 7, backgroundColor: '#007F86' },
  buttonText: { color: '#FFFFFF', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  removeButton: { minHeight: 42, justifyContent: 'center', paddingHorizontal: 12 },
  removeText: { color: '#B42318', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  hint: { marginTop: 6, color: '#73777A', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  error: { marginTop: 7, color: '#B42318', fontFamily: 'Poppins_400Regular', fontSize: 11 },
});
