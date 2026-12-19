import { DarkTheme, DefaultTheme, Stack, ThemeProvider } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, useColorScheme } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { AnimatedSplashOverlay } from '@/components/animated-icon';
import { NotificationCenterProvider } from '@/components/NotificationCenter';
import { AuthProvider, useAuth } from '@/hooks/useAuth';

import {
  useFonts,
  Poppins_400Regular_Italic,
  Poppins_300Light_Italic,
  Poppins_300Light,
  Poppins_400Regular,
  Poppins_500Medium,
  Poppins_600SemiBold
} from '@expo-google-fonts/poppins';

import {
  Roboto_400Regular,
  Roboto_500Medium,
  Roboto_600SemiBold,
  Roboto_700Bold
} from '@expo-google-fonts/roboto';

SplashScreen.preventAutoHideAsync();

/**
 * Root Stack, gated on auth state. When isAuthenticated flips (via
 * signIn()/signOut() from useAuth), this re-renders and expo-router
 * automatically navigates to the newly-available group — no manual
 * router.replace() needed from LoginScreen.
 */
function RootNavigator() {
  const {
    isAuthenticated,
    isLoading,
    mustChangePassword,
    isDriver,
    applicationStatus,
    canAccessDriverApp,
    retryApplicationStatus,
  } = useAuth();

  if (isLoading) {
    return <ApplicationCheckScreen loading onRetry={async () => undefined} />;
  }

  if (isAuthenticated && (applicationStatus === 'unknown' || applicationStatus === 'error')) {
    return <ApplicationCheckScreen loading={false} onRetry={retryApplicationStatus} />;
  }

  return (
    <Stack screenOptions={{ headerShown: false, animation: 'slide_from_right', animationDuration: 0 }}>
      <Stack.Protected guard={isAuthenticated}>
        <Stack.Screen name="change-password" options={{ gestureEnabled: !mustChangePassword }} />
      </Stack.Protected>
      <Stack.Protected guard={isAuthenticated && canAccessDriverApp && !mustChangePassword}>
        <Stack.Screen name="tabs" />
        <Stack.Screen name="edit-profile" />
      </Stack.Protected>
      <Stack.Protected guard={isAuthenticated && isDriver && (applicationStatus === 'pending' || applicationStatus === 'rejected')}>
        <Stack.Screen name="application" />
      </Stack.Protected>
      <Stack.Protected guard={!isAuthenticated}>
        <Stack.Screen name="entrance" options={{ animation: 'none' }} />
        <Stack.Screen name="login" options={{ animation: 'none' }} />
        <Stack.Screen name="register" />
        <Stack.Screen name="forgot-password" />
      </Stack.Protected>
    </Stack>
  );
}

function ApplicationCheckScreen({ loading, onRetry }: { loading: boolean; onRetry: () => Promise<void> }) {
  const [retrying, setRetrying] = useState(false);

  const retry = async () => {
    setRetrying(true);
    try {
      await onRetry();
    } finally {
      setRetrying(false);
    }
  };

  return (
    <View style={gateStyles.screen}>
      {loading || retrying ? <ActivityIndicator size="large" color="#00A99D" /> : null}
      <Text style={gateStyles.title}>
        {loading ? 'Checking application status…' : 'Could not check your application status.'}
      </Text>
      {!loading ? (
        <Pressable accessibilityRole="button" onPress={() => void retry()} style={gateStyles.button}>
          <Text style={gateStyles.buttonText}>{retrying ? 'Retrying…' : 'Retry'}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const gateStyles = StyleSheet.create({
  screen: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 28, backgroundColor: '#D3DFEA' },
  title: { marginTop: 14, color: '#111111', fontFamily: 'Poppins_500Medium', fontSize: 15, textAlign: 'center' },
  button: { marginTop: 18, paddingHorizontal: 28, paddingVertical: 12, borderRadius: 6, backgroundColor: '#00A99D' },
  buttonText: { color: '#FFFFFF', fontFamily: 'Poppins_500Medium', fontSize: 14 },
});

export default function RootLayout() {
  const colorScheme = useColorScheme();
  const [loaded, error] =useFonts({
    Poppins_400Regular_Italic,
    Poppins_300Light_Italic,
    Poppins_300Light,
    Poppins_400Regular,
    Poppins_500Medium,
    Poppins_600SemiBold,
    Roboto_400Regular,
    Roboto_500Medium,
    Roboto_600SemiBold,
    Roboto_700Bold
  })

  return (
    <SafeAreaProvider>
      <ThemeProvider value={colorScheme === 'dark' ? DarkTheme : DefaultTheme}>
        <AnimatedSplashOverlay />
        <AuthProvider>
          <NotificationCenterProvider>
            <RootNavigator />
          </NotificationCenterProvider>
        </AuthProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  );
}
