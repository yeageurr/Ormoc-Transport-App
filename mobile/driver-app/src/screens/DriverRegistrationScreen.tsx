import { isAxiosError } from 'axios';
import { useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Image,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { SafeAreaView } from 'react-native-safe-area-context';

import { registerDriver, type DriverRegistrationRequest } from '@/api/registrationAPI';

type FieldName =
  | 'first_name'
  | 'last_name'
  | 'contact_number'
  | 'username'
  | 'email'
  | 'license_num'
  | 'license_expiry'
  | 'password'
  | 'confirm_password';

type FieldErrors = Partial<Record<FieldName, string>>;

const PASSWORD_RULE = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/;
const USERNAME_RULE = /^[A-Za-z0-9_.]{3,30}$/;

function getPhilippineToday(): string {
  return new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

function isRealDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00.000Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function utf8ByteLength(value: string): number {
  return Array.from(value).reduce((total, character) => {
    const codePoint = character.codePointAt(0) ?? 0;
    if (codePoint <= 0x7f) return total + 1;
    if (codePoint <= 0x7ff) return total + 2;
    if (codePoint <= 0xffff) return total + 3;
    return total + 4;
  }, 0);
}

function getRetryAfterMessage(secondsValue: unknown): string {
  const seconds = Number(secondsValue);
  if (!Number.isFinite(seconds) || seconds < 1) {
    return 'Please try again after the rate limit resets.';
  }
  const roundedSeconds = Math.ceil(seconds);
  const wait = roundedSeconds >= 60
    ? `${Math.ceil(roundedSeconds / 60)} minute${Math.ceil(roundedSeconds / 60) === 1 ? '' : 's'}`
    : `${roundedSeconds} second${roundedSeconds === 1 ? '' : 's'}`;
  return `Please try again in ${wait}.`;
}

function duplicateField(message: string): FieldName | null {
  const fields: Record<string, FieldName> = {
    'contact_number is already registered.': 'contact_number',
    'license_num is already registered.': 'license_num',
    'email is already registered.': 'email',
    'username is already registered.': 'username',
  };
  return fields[message] ?? null;
}

function validationField(value: unknown): FieldName | null {
  const fields: FieldName[] = [
    'first_name', 'last_name', 'contact_number', 'username', 'email',
    'license_num', 'license_expiry', 'password', 'confirm_password',
  ];
  return typeof value === 'string' && fields.includes(value as FieldName)
    ? value as FieldName
    : null;
}

export default function DriverRegistrationScreen() {
  const router = useRouter();
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [contactNumber, setContactNumber] = useState('');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [licenseNumber, setLicenseNumber] = useState('');
  const [licenseExpiry, setLicenseExpiry] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const submitInFlight = useRef(false);

  useEffect(() => () => {
    setPassword('');
    setConfirmPassword('');
  }, []);

  const updateFieldError = (field: FieldName) => {
    setFieldErrors((current) => ({ ...current, [field]: undefined }));
    if (error) setError('');
  };

  const validate = (submittedPassword: string, submittedConfirmation: string): FieldErrors => {
    const next: FieldErrors = {};
    const first = firstName.trim();
    const last = lastName.trim();
    const phone = contactNumber.trim();
    const chosenUsername = username.trim();
    const license = licenseNumber.trim();
    const expiry = licenseExpiry.trim();
    const normalizedEmail = email.trim();

    if (!first) next.first_name = 'Enter your first name.';
    if (!last) next.last_name = 'Enter your last name.';
    if (!/^\d{11}$/.test(phone)) next.contact_number = 'Enter exactly 11 digits.';
    if (chosenUsername && !USERNAME_RULE.test(chosenUsername)) {
      next.username = 'Use 3 to 30 letters, numbers, underscores or periods.';
    } else if (/^\d+$/.test(chosenUsername) && chosenUsername !== phone) {
      next.username = 'A numeric username must match your phone number.';
    }
    if (normalizedEmail && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
      next.email = 'Enter a valid email address.';
    }
    if (license.length < 1 || license.length > 13) {
      next.license_num = 'Enter a license number from 1 to 13 characters.';
    }
    if (!isRealDate(expiry)) {
      next.license_expiry = 'Enter a real date in YYYY-MM-DD format.';
    } else if (expiry < getPhilippineToday()) {
      next.license_expiry = 'License expiry cannot be before today in the Philippines.';
    }
    if (!PASSWORD_RULE.test(submittedPassword)) {
      next.password = 'Use at least 8 characters with uppercase, lowercase and a number.';
    } else if (utf8ByteLength(submittedPassword) > 72) {
      next.password = 'Password must be no more than 72 UTF-8 bytes.';
    }
    if (submittedPassword !== submittedConfirmation) {
      next.confirm_password = 'Passwords do not match.';
    }
    return next;
  };

  const handleSubmit = async () => {
    if (submitInFlight.current) return;
    submitInFlight.current = true;
    const submittedPassword = password;
    const submittedConfirmation = confirmPassword;
    setFieldErrors({});
    setError('');
    setLoading(true);
    try {
      const validationErrors = validate(submittedPassword, submittedConfirmation);
      if (Object.keys(validationErrors).length > 0) {
        setFieldErrors(validationErrors);
        return;
      }

      const trimmedUsername = username.trim();
      const loginUsername = (trimmedUsername || contactNumber.trim()).toLowerCase();
      const payload: DriverRegistrationRequest = {
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        contact_number: contactNumber.trim(),
        ...(trimmedUsername ? { username: trimmedUsername } : {}),
        ...(email.trim() ? { email: email.trim().toLowerCase() } : {}),
        license_num: licenseNumber.trim(),
        license_expiry: `${licenseExpiry.trim()}T00:00:00+08:00`,
        password: submittedPassword,
      };

      await registerDriver(payload);
      setPassword('');
      setConfirmPassword('');
      Alert.alert(
        'Application submitted',
        'Your driver application was submitted. You can log in after review.',
        [{ text: 'Continue', onPress: () => router.replace({ pathname: '/login', params: { username: loginUsername, registrationPrefill: 'true' } }) }],
        { cancelable: false },
      );
    } catch (registrationError) {
      if (isAxiosError(registrationError)) {
        const statusCode = registrationError.response?.status;
        const errorBody = registrationError.response?.data?.error;
        const message = typeof errorBody?.message === 'string' ? errorBody.message : '';
        if (statusCode === 409) {
          const field = duplicateField(message);
          if (field) setFieldErrors({ [field]: message || 'This value is already registered.' });
          else setError(message || 'This information is already registered.');
        } else if (statusCode === 429) {
          const retryAfter = registrationError.response?.headers?.['retry-after'];
          setError(`${message || 'Too many registration attempts.'} ${getRetryAfterMessage(retryAfter)}`);
        } else if (statusCode === 422) {
          const details = errorBody?.details;
          if (Array.isArray(details)) {
            const mappedErrors: FieldErrors = {};
            let hasUnmappedError = false;
            details.forEach((item: { field?: unknown; message?: unknown }) => {
              const field = validationField(item.field);
              if (field && typeof item.message === 'string') {
                mappedErrors[field] = item.message;
              } else {
                hasUnmappedError = true;
              }
            });
            if (Object.keys(mappedErrors).length > 0) setFieldErrors(mappedErrors);
            if (hasUnmappedError || Object.keys(mappedErrors).length === 0) {
              setError(message || 'Please check the information and try again.');
            }
          } else {
            setError(message || 'Please check the information and try again.');
          }
        } else {
          setError(message || 'Could not submit your application. Check your connection and try again.');
        }
      } else {
        setError('Could not submit your application. Check your connection and try again.');
      }
    } finally {
      submitInFlight.current = false;
      setLoading(false);
    }
  };

  const fieldStyle = (field: FieldName) => [styles.inputWrapper, fieldErrors[field] ? styles.inputError : null];

  return (
    <SafeAreaView style={styles.safeArea} edges={['top', 'bottom']}>
      <StatusBar barStyle="dark-content" backgroundColor={COLORS.background} />
      <KeyboardAvoidingView
        style={styles.keyboardView}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          <View style={styles.logoWrap}>
            <Image
              source={require('@/assets/images/ormoc-driver-mark.png')}
              style={styles.logo}
              resizeMode="contain"
              accessibilityLabel="Ormoc City bus logo"
            />
          </View>
          <Text style={styles.title}>Create your Driver Account</Text>

          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Personal details</Text>
            <Text style={styles.fieldLabel}>First name</Text>
            <View style={fieldStyle('first_name')}>
              <TextInput style={styles.input} value={firstName} onChangeText={(value) => { setFirstName(value); updateFieldError('first_name'); }} autoCapitalize="words" maxLength={50} accessibilityLabel="First name" />
            </View>
            {fieldErrors.first_name ? <Text style={styles.fieldError}>{fieldErrors.first_name}</Text> : null}

            <Text style={styles.fieldLabel}>Last name</Text>
            <View style={fieldStyle('last_name')}>
              <TextInput style={styles.input} value={lastName} onChangeText={(value) => { setLastName(value); updateFieldError('last_name'); }} autoCapitalize="words" maxLength={50} accessibilityLabel="Last name" />
            </View>
            {fieldErrors.last_name ? <Text style={styles.fieldError}>{fieldErrors.last_name}</Text> : null}

            <Text style={styles.fieldLabel}>Contact number</Text>
            <View style={fieldStyle('contact_number')}>
              <TextInput style={styles.input} value={contactNumber} onChangeText={(value) => { setContactNumber(value.replace(/\D/g, '').slice(0, 11)); updateFieldError('contact_number'); }} keyboardType="number-pad" maxLength={11} accessibilityLabel="Contact number" />
            </View>
            {fieldErrors.contact_number ? <Text style={styles.fieldError}>{fieldErrors.contact_number}</Text> : null}

            <Text style={styles.fieldLabel}>Username (optional)</Text>
            <View style={fieldStyle('username')}>
              <TextInput style={styles.input} value={username} onChangeText={(value) => { setUsername(value); updateFieldError('username'); }} autoCapitalize="none" autoCorrect={false} maxLength={30} accessibilityLabel="Username, optional" />
            </View>
            <Text style={styles.hint}>Leave blank to use your phone number. Use 3–30 letters, numbers, underscores or periods. A numeric username must match your phone.</Text>
            {fieldErrors.username ? <Text style={styles.fieldError}>{fieldErrors.username}</Text> : null}

            <Text style={styles.fieldLabel}>Email (optional)</Text>
            <View style={fieldStyle('email')}>
              <TextInput style={styles.input} value={email} onChangeText={(value) => { setEmail(value); updateFieldError('email'); }} keyboardType="email-address" autoCapitalize="none" autoCorrect={false} accessibilityLabel="Email, optional" />
            </View>
            {fieldErrors.email ? <Text style={styles.fieldError}>{fieldErrors.email}</Text> : null}

            <Text style={styles.sectionTitle}>Driver license</Text>
            <Text style={styles.fieldLabel}>License number</Text>
            <View style={fieldStyle('license_num')}>
              <TextInput style={styles.input} value={licenseNumber} onChangeText={(value) => { setLicenseNumber(value); updateFieldError('license_num'); }} maxLength={13} autoCapitalize="characters" accessibilityLabel="License number" />
            </View>
            {fieldErrors.license_num ? <Text style={styles.fieldError}>{fieldErrors.license_num}</Text> : null}

            <Text style={styles.fieldLabel}>License expiry (YYYY-MM-DD)</Text>
            <View style={fieldStyle('license_expiry')}>
              <TextInput style={styles.input} value={licenseExpiry} onChangeText={(value) => { setLicenseExpiry(value.slice(0, 10)); updateFieldError('license_expiry'); }} placeholder="2030-01-29" placeholderTextColor={COLORS.placeholder} maxLength={10} keyboardType="numbers-and-punctuation" autoCapitalize="none" accessibilityLabel="License expiry, YYYY-MM-DD" />
            </View>
            {fieldErrors.license_expiry ? <Text style={styles.fieldError}>{fieldErrors.license_expiry}</Text> : null}

            <Text style={styles.sectionTitle}>Password</Text>
            <Text style={styles.fieldLabel}>Password</Text>
            <View style={fieldStyle('password')}>
              <TextInput style={styles.input} value={password} onChangeText={(value) => { setPassword(value); updateFieldError('password'); }} secureTextEntry={!passwordVisible} autoCapitalize="none" autoCorrect={false} accessibilityLabel="Password" />
              <Pressable accessibilityRole="button" accessibilityLabel={passwordVisible ? 'Hide passwords' : 'Show passwords'} onPress={() => setPasswordVisible((visible) => !visible)} hitSlop={10} style={styles.eyeButton}>
                <Ionicons name={passwordVisible ? 'eye-off-outline' : 'eye-outline'} size={18} color={COLORS.ink} />
              </Pressable>
            </View>
            <Text style={styles.hint}>At least 8 characters, with uppercase, lowercase and a number; maximum 72 UTF-8 bytes.</Text>
            {fieldErrors.password ? <Text style={styles.fieldError}>{fieldErrors.password}</Text> : null}

            <Text style={styles.fieldLabel}>Confirm password</Text>
            <View style={fieldStyle('confirm_password')}>
              <TextInput style={styles.input} value={confirmPassword} onChangeText={(value) => { setConfirmPassword(value); updateFieldError('confirm_password'); }} secureTextEntry={!passwordVisible} autoCapitalize="none" autoCorrect={false} accessibilityLabel="Confirm password" onSubmitEditing={handleSubmit} />
            </View>
            {fieldErrors.confirm_password ? <Text style={styles.fieldError}>{fieldErrors.confirm_password}</Text> : null}

            {error ? (
              <View style={styles.errorBanner} accessibilityRole="alert">
                <Ionicons name="close-outline" size={16} color={COLORS.error} />
                <Text style={styles.errorText}>{error}</Text>
              </View>
            ) : null}

            <Pressable onPress={handleSubmit} disabled={loading} style={({ pressed }) => [styles.submitButton, pressed && styles.submitButtonPressed, loading && styles.submitButtonDisabled]}>
              {loading ? <ActivityIndicator color={COLORS.white} /> : <Text style={styles.submitButtonText}>Submit application</Text>}
            </Pressable>
            <Pressable accessibilityRole="button" onPress={() => router.back()} hitSlop={8} style={styles.backButton}>
              <Text style={styles.backText}>Back to Login</Text>
            </Pressable>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const COLORS = {
  background: '#D3DFEA',
  white: '#FFFFFF',
  ink: '#111111',
  placeholder: '#73777A',
  border: '#A9ADB0',
  primary: '#00A99D',
  primaryPressed: '#00988E',
  error: '#F04444',
  errorBorder: '#FF8D8D',
  errorBackground: '#FFDADA',
};

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: COLORS.background },
  keyboardView: { flex: 1 },
  content: { flexGrow: 1, width: '100%', alignItems: 'center', paddingHorizontal: 18, paddingTop: 28, paddingBottom: 24 },
  logoWrap: { width: 82, height: 82 },
  logo: { width: '100%', height: '100%' },
  title: { width: '100%', marginTop: 15, marginBottom: 20, color: COLORS.ink, fontFamily: 'Poppins_600SemiBold', fontSize: 17, lineHeight: 29, includeFontPadding: false, textAlign: 'center' },
  card: { width: '100%', backgroundColor: COLORS.white, borderRadius: 8, paddingHorizontal: 12, paddingTop: 16, paddingBottom: 18 },
  sectionTitle: { marginTop: 7, marginBottom: 12, color: COLORS.primary, fontFamily: 'Poppins_600SemiBold', fontSize: 14 },
  fieldLabel: { marginBottom: 6, color: COLORS.ink, fontFamily: 'Poppins_500Medium', fontSize: 12, lineHeight: 16 },
  inputWrapper: { minHeight: 44, flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderColor: COLORS.border, borderRadius: 7, paddingHorizontal: 12, backgroundColor: COLORS.white, marginBottom: 9 },
  inputError: { borderColor: COLORS.errorBorder },
  input: { flex: 1, minHeight: 42, padding: 0, color: COLORS.ink, fontFamily: 'Poppins_400Regular', fontSize: 12 },
  eyeButton: { padding: 4 },
  hint: { marginTop: -4, marginBottom: 10, color: COLORS.placeholder, fontFamily: 'Poppins_400Regular', fontSize: 10, lineHeight: 15 },
  fieldError: { marginTop: -5, marginBottom: 9, color: COLORS.error, fontFamily: 'Poppins_400Regular', fontSize: 10, lineHeight: 14 },
  errorBanner: { minHeight: 30, marginTop: 8, paddingHorizontal: 6, paddingVertical: 4, flexDirection: 'row', alignItems: 'center', borderRadius: 3, backgroundColor: COLORS.errorBackground },
  errorText: { flex: 1, marginLeft: 5, color: COLORS.error, fontFamily: 'Poppins_400Regular', fontSize: 10, lineHeight: 15 },
  submitButton: { minHeight: 48, marginTop: 18, alignItems: 'center', justifyContent: 'center', borderRadius: 5, backgroundColor: COLORS.primary },
  submitButtonPressed: { backgroundColor: COLORS.primaryPressed },
  submitButtonDisabled: { opacity: 0.7 },
  submitButtonText: { color: COLORS.white, fontFamily: 'Poppins_500Medium', fontSize: 16 },
  backButton: { alignItems: 'center', marginTop: 13, padding: 5 },
  backText: { color: COLORS.ink, fontFamily: 'Poppins_500Medium', fontSize: 13 },
});
