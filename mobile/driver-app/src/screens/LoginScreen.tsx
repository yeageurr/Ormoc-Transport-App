import React, { useState } from 'react';
import axios from 'axios';
import { useLocalSearchParams, useRouter } from 'expo-router';
import {
  ActivityIndicator,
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

import { getCurrentUser, isSessionRevoked, loginDriver } from '@/api/authAPI';
import { useAuth } from '@/hooks/useAuth';

export default function LoginScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ username?: string; registrationPrefill?: string }>();
  const { signIn, signOut, refreshApplicationStatus } = useAuth();

  const [usernameOverride, setUsernameOverride] = useState<string | null>(null);
  const registrationPrefill = params.registrationPrefill === 'true';
  const username = registrationPrefill && typeof params.username === 'string'
    ? params.username
    : usernameOverride ?? (typeof params.username === 'string' ? params.username : '');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [checkingApplicationStatus, setCheckingApplicationStatus] = useState(false);
  const [error, setError] = useState('');

  const handleLogin = async (): Promise<void> => {
    if (!username.trim() || !password) {
      setError('Please enter your username or phone and password.');
      return;
    }

    setError('');
    setLoading(true);
    try {
      const response = await loginDriver(username.trim(), password);
      // Use /auth/me to establish the account role. Its driver application
      // field is not authoritative; driver status comes from its own endpoint.
      let authMeSucceeded = false;
      const account = await getCurrentUser().then((user) => {
        authMeSucceeded = true;
        return user;
      }).catch(() => response.user);
      const requiresPasswordChange = Boolean(
        account.must_change_password ?? response.must_change_password,
      );
      const accountRole = typeof account?.role === 'string' && account.role.trim()
        ? account.role
        : null;
      if (!accountRole) {
        signIn(account.first_name, requiresPasswordChange, null, 'error');
        return;
      }

      if (accountRole === 'driver') {
        if (!authMeSucceeded) {
          signIn(account.first_name, requiresPasswordChange, accountRole, 'error');
          return;
        }

        try {
          setCheckingApplicationStatus(true);
          const applicationStatus = (await refreshApplicationStatus()) ?? 'error';
          signIn(account.first_name, requiresPasswordChange, accountRole, applicationStatus);
          if (requiresPasswordChange) {
            router.replace('/change-password' as never);
          } else if (applicationStatus === 'pending' || applicationStatus === 'rejected') {
            router.replace('/application' as never);
          } else if (applicationStatus === 'approved') {
            router.replace('/tabs' as never);
          }
        } catch (statusError) {
          if (isSessionRevoked(statusError)) {
            await signOut();
            throw statusError;
          }
          signIn(account.first_name, requiresPasswordChange, accountRole, 'error');
        } finally {
          setCheckingApplicationStatus(false);
        }
        return;
      }

      // Preserve existing behavior for any account that is not a driver.
      signIn(account.first_name, requiresPasswordChange, accountRole, 'approved');
      router.replace((requiresPasswordChange ? '/change-password' : '/tabs') as never);
    } catch (loginError) {
      if (axios.isAxiosError(loginError)) {
        const detail = loginError.response?.data?.error?.message || loginError.response?.data?.detail;
        if (loginError.response?.status === 401) {
          setError(
            typeof detail === 'string' && detail.toLowerCase().includes('incorrect password')
              ? 'Incorrect password. Please try again.'
              : "Account doesn't exist.",
          );
        } else {
          setError(
            loginError.response?.status === 403 && detail?.toLowerCase().includes('suspended')
              ? 'Your account has been suspended, please try contacting your system administrator for further assistance'
              : detail || 'Unable to sign in. Please try again.',
          );
        }
      } else if (loginError instanceof Error) {
        setError(loginError.message);
      } else {
        setError('Unable to sign in. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const clearError = () => {
    if (error) setError('');
  };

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

          <Text style={styles.title}>
            Login your Driver Account
          </Text>

          <View style={styles.card}>
            <View>
              <Text style={styles.fieldLabel}>Username or Phone</Text>
              <View style={[styles.inputWrapper, error && styles.inputError]}>
                <Ionicons name="person-outline" size={17} color={COLORS.ink} style={styles.inputIcon} />
                <TextInput
                  style={styles.input}
                  placeholder="09xxxxxxxxx"
                  placeholderTextColor={COLORS.placeholder}
                  autoCapitalize="none"
                  autoCorrect={false}
                  value={username}
                  onChangeText={(value) => {
                    setUsernameOverride(value);
                    if (registrationPrefill) router.setParams({ registrationPrefill: undefined });
                    clearError();
                  }}
                  returnKeyType="next"
                  accessibilityLabel="Username or phone"
                />
              </View>
            </View>

            <View style={styles.passwordGroup}>
              <Text style={styles.fieldLabel}>Password</Text>
              <View style={[styles.inputWrapper, error && styles.inputError]}>
                <Ionicons name="key-outline" size={17} color={COLORS.ink} style={styles.inputIcon} />
                <TextInput
                  style={styles.input}
                  placeholder="••••••••"
                  placeholderTextColor={COLORS.placeholder}
                  secureTextEntry={!showPassword}
                  autoCapitalize="none"
                  autoCorrect={false}
                  value={password}
                  onChangeText={(value) => {
                    setPassword(value);
                    clearError();
                  }}
                  returnKeyType="done"
                  onSubmitEditing={handleLogin}
                  accessibilityLabel="Password"
                />
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={showPassword ? 'Hide password' : 'Show password'}
                  onPress={() => setShowPassword((visible) => !visible)}
                  hitSlop={10}
                  style={styles.eyeButton}
                >
                  <Ionicons
                    name={showPassword ? 'eye-off-outline' : 'eye-outline'}
                    size={18}
                    color={COLORS.ink}
                  />
                </Pressable>
              </View>
            </View>

            {error ? (
              <View style={styles.errorBanner} accessibilityRole="alert">
                <Ionicons name="close-outline" size={16} color={COLORS.error} />
                <Text style={styles.errorText}>{error}</Text>
              </View>
            ) : null}

            <View>
              <Pressable
                onPress={handleLogin}
                disabled={loading}
                style={({ pressed }) => [
                  styles.loginButton,
                  error && styles.loginButtonAfterError,
                  pressed && styles.loginButtonPressed,
                  loading && styles.loginButtonDisabled,
                ]}
              >
                {loading ? (
                  <ActivityIndicator color={COLORS.white} />
                ) : (
                  <View style={styles.loginButtonContent}>
                    <Text style={styles.loginButtonText}>Login</Text>
                  </View>
                )}
              </Pressable>
            </View>
            {checkingApplicationStatus ? (
              <Text style={styles.checkingStatusText}>Checking application status…</Text>
            ) : null}

            <View style={styles.forgotWrap}>
              <Pressable
                accessibilityRole="button"
                onPress={() => router.push('/forgot-password')}
                hitSlop={8}
              >
                <Text style={styles.forgotText}>Forgot password?</Text>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                onPress={() => {
                  router.push('/register' as never);
                }}
                hitSlop={8}
              >
                <Text style={styles.registerText}>Create a driver account</Text>
              </Pressable>
            </View>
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
  safeArea: {
    flex: 1,
    backgroundColor: COLORS.background,
  },
  keyboardView: {
    flex: 1,
  },
  content: {
    flexGrow: 1,
    width: '100%',
    alignItems: 'center',
    paddingHorizontal: 18,
    paddingTop: 38,
  },
  logoWrap: {
    width: 108,
    height: 108,
  },
  logo: {
    width: '100%',
    height: '100%',
  },
  title: {
    width: '100%',
    marginTop: 25,
    marginBottom: 46,
    paddingHorizontal: 8,
    color: COLORS.ink,
    fontFamily: 'Poppins_600SemiBold',
    fontSize: 17,
    lineHeight: 29,
    includeFontPadding: false,
    textAlign: 'center',
  },
  card: {
    width: '100%',
    backgroundColor: COLORS.white,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingTop: 16,
    paddingBottom: 14,
    flexDirection: 'column',
  },
  fieldLabel: {
    marginBottom: 8,
    color: COLORS.ink,
    fontFamily: 'Poppins_500Medium',
    fontSize: 12,
    lineHeight: 15,
  },
  inputWrapper: {
    height: 46,
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: 7,
    paddingHorizontal: 12,
    backgroundColor: COLORS.white,
    marginBottom: 10
  },
  inputError: {
    borderColor: COLORS.errorBorder,
  },
  inputIcon: {
    marginRight: 13,
  },
  input: {
    flex: 1,
    height: '100%',
    padding: 0,
    color: COLORS.ink,
    fontFamily: 'Poppins_400Regular',
    fontSize: 12,
  },
  passwordGroup: {
    marginTop: 10,
  },
  eyeButton: {
    padding: 3,
  },
  errorBanner: {
    minHeight: 26,
    marginTop: 28,
    paddingHorizontal: 4,
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 3,
    backgroundColor: COLORS.errorBackground,
  },
  errorText: {
    flex: 1,
    marginLeft: 5,
    color: COLORS.error,
    fontFamily: 'Poppins_400Regular',
    fontSize: 10,
    lineHeight: 14,
  },
  loginButton: {
    minHeight: 48,
    marginTop: 29,
    paddingVertical: 8,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: 5,
    backgroundColor: COLORS.primary,
  },
  loginButtonAfterError: {
    marginTop: 11,
  },
  loginButtonPressed: {
    backgroundColor: COLORS.primaryPressed,
  },
  loginButtonDisabled: {
    opacity: 0.7,
  },
  checkingStatusText: {
    marginTop: 8,
    color: COLORS.placeholder,
    fontFamily: 'Poppins_400Regular',
    fontSize: 11,
    textAlign: 'center',
  },
  loginButtonContent: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  loginButtonText: {
    color: COLORS.white,
    fontFamily: 'Poppins_500Medium',
    fontSize: 17,
    lineHeight: 25,
    includeFontPadding: false,
  },
  forgotWrap: {
    width: '100%',
    alignItems: 'center',
    marginTop: 10,
    paddingHorizontal: 8,
  },
  forgotText: {
    width: '100%',
    color: COLORS.ink,
    fontFamily: 'Poppins_500Medium',
    fontSize: 13,
    lineHeight: 22,
    includeFontPadding: false,
    textAlign: 'center',
    marginBottom: 10
  },
  registerText: {
    width: '100%',
    color: COLORS.primary,
    fontFamily: 'Poppins_500Medium',
    fontSize: 13,
    lineHeight: 22,
    includeFontPadding: false,
    textAlign: 'center',
    marginBottom: 10,
  },
});
