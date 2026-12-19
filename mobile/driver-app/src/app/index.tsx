import { Redirect } from 'expo-router';

import { useAuth } from '@/hooks/useAuth';

/** Resolves the app's root deep link to the appropriate authenticated route. */
export default function Index() {
  const { isAuthenticated, isLoading, mustChangePassword, isDriver, applicationStatus } = useAuth();

  if (isLoading) {
    return null;
  }

  if (!isAuthenticated) return <Redirect href="/entrance" />;
  if (applicationStatus === 'unknown' || applicationStatus === 'error') return null;
  if (mustChangePassword) return <Redirect href="/change-password" />;
  if (isDriver && (applicationStatus === 'pending' || applicationStatus === 'rejected')) {
    return <Redirect href={'/application' as never} />;
  }
  if (isDriver && applicationStatus !== 'approved') return null;
  return <Redirect href="/tabs" />;
}
