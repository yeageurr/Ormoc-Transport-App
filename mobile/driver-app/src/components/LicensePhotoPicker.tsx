import { Image } from 'expo-image';
import * as ImageManipulator from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';

import type { LicensePhoto } from '@/types/licensePhoto';

const MAX_LICENSE_PHOTO_BYTES = 5 * 1024 * 1024;

interface LicensePhotoPickerProps {
  photo: LicensePhoto | null;
  onPhotoChange: (photo: LicensePhoto | null) => void;
  consentAccepted: boolean;
  onConsentChange: (accepted: boolean) => void;
  required: boolean;
}

function base64ByteLength(value: string): number {
  const padding = value.endsWith('==') ? 2 : value.endsWith('=') ? 1 : 0;
  return Math.floor((value.length * 3) / 4) - padding;
}

export default function LicensePhotoPicker({
  photo,
  onPhotoChange,
  consentAccepted,
  onConsentChange,
  required,
}: LicensePhotoPickerProps) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const pickPhoto = async (fromCamera: boolean) => {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      if (fromCamera) {
        const permission = await ImagePicker.requestCameraPermissionsAsync();
        if (!permission.granted) {
          Alert.alert(
            'Camera permission needed',
            permission.canAskAgain
              ? 'Allow camera access to take a photo of your driver license.'
              : 'Camera access is disabled. Enable camera permission for this app in Settings, then try again.',
          );
          return;
        }
      }

      const result = fromCamera
        ? await ImagePicker.launchCameraAsync({
          mediaTypes: ['images'],
          quality: 1,
          preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
        })
        : await ImagePicker.launchImageLibraryAsync({
          mediaTypes: ['images'],
          quality: 1,
          preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
        });
      if (result.canceled || !result.assets[0]) return;

      const asset = result.assets[0];
      const targetWidth = Math.min(asset.width || 2000, 2000);
      const processed = await ImageManipulator.manipulateAsync(
        asset.uri,
        [{ resize: { width: targetWidth } }],
        { compress: 0.76, format: ImageManipulator.SaveFormat.JPEG, base64: true },
      );
      if (!processed.base64) {
        setError('Could not check the processed photo size. Choose the photo again and retry.');
        return;
      }
      if (base64ByteLength(processed.base64) > MAX_LICENSE_PHOTO_BYTES) {
        setError('Photo too large. Choose or take a photo that is 5 MiB or smaller.');
        return;
      }

      onPhotoChange({ uri: processed.uri, name: 'driver-license.jpg', type: 'image/jpeg' });
      onConsentChange(false);
    } catch {
      setError('Could not prepare that photo. Choose a JPEG or PNG and try again.');
    } finally {
      setBusy(false);
    }
  };

  const openChoices = () => Alert.alert('Driver license photo', 'Choose how to add the photo.', [
    { text: 'Take photo', onPress: () => { void pickPhoto(true); } },
    { text: 'Choose from photos', onPress: () => { void pickPhoto(false); } },
    { text: 'Cancel', style: 'cancel' },
  ]);

  return (
    <View style={styles.container}>
      <Text style={styles.label}>License photo {required ? '(required)' : '(optional)'}</Text>
      {photo ? <Image source={{ uri: photo.uri }} style={styles.preview} contentFit="contain" accessibilityLabel="Selected license photo preview" /> : null}
      <View style={styles.actions}>
        <Pressable accessibilityRole="button" disabled={busy} onPress={openChoices} style={styles.button}>
          <Text style={styles.buttonText}>{busy ? 'Preparing photo…' : photo ? 'Replace photo' : 'Add photo'}</Text>
        </Pressable>
        {photo ? (
          <Pressable accessibilityRole="button" disabled={busy} onPress={() => { onPhotoChange(null); onConsentChange(false); setError(''); }} style={styles.removeButton}>
            <Text style={styles.removeText}>Remove</Text>
          </Pressable>
        ) : null}
      </View>
      <Text style={styles.hint}>JPEG or PNG, up to 5 MiB after processing.</Text>
      <Pressable
        accessibilityRole="checkbox"
        accessibilityState={{ checked: consentAccepted }}
        onPress={() => onConsentChange(!consentAccepted)}
        style={styles.consentRow}
      >
        <View style={[styles.checkbox, consentAccepted ? styles.checkboxChecked : null]}>
          {consentAccepted ? <Text style={styles.checkmark}>✓</Text> : null}
        </View>
        <Text style={styles.consentText}>
          {"I agree that my driver's license photo and selfie will be collected and stored, and reviewed by authorized administrators to verify my identity and driver application."}
        </Text>
      </Pressable>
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
  removeText: { color: '#B42318', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  hint: { marginTop: 6, color: '#73777A', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  consentRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 9, marginTop: 12 },
  checkbox: { width: 20, height: 20, alignItems: 'center', justifyContent: 'center', marginTop: 1, borderWidth: 1, borderColor: '#7A858F', borderRadius: 4 },
  checkboxChecked: { borderColor: '#007F86', backgroundColor: '#007F86' },
  checkmark: { color: '#FFFFFF', fontSize: 15, lineHeight: 18 },
  consentText: { flex: 1, color: '#333333', fontFamily: 'Poppins_400Regular', fontSize: 11, lineHeight: 17 },
  error: { marginTop: 7, color: '#B42318', fontFamily: 'Poppins_400Regular', fontSize: 11 },
});
