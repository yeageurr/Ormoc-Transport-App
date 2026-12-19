import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { AppState } from 'react-native';

import {
  getCurrentUser,
  getMyApplicationStatus,
  getStoredToken,
  isKnownApplicationStatus,
  isSessionRevoked,
  logoutDriver as logoutDriverRequest,
  registerApplicationStatusHandler,
  type ApplicationStatus,
  type ApplicationStatusResponse,
} from '@/api/authAPI';

const SESSION_CHECK_INTERVAL_MS = 15_000;

interface AuthContextValue {
  isAuthenticated: boolean;
  isLoading: boolean;
  fullName: string | null;
  mustChangePassword: boolean;
  accountRole: string | null;
  isDriver: boolean;
  applicationStatus: ApplicationStatus;
  applicationDetails: ApplicationStatusResponse | null;
  applicationDetailsReceivedAt: number | null;
  canAccessDriverApp: boolean;
  signIn: (
    fullName?: string | null,
    mustChangePassword?: boolean,
    accountRole?: string | null,
    applicationStatus?: ApplicationStatus,
  ) => void;
  completePasswordChange: () => void;
  refreshUser: () => Promise<boolean>;
  retryApplicationStatus: () => Promise<void>;
  refreshApplicationStatus: () => Promise<ApplicationStatus | null>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function userFullName(user: { first_name: string | null; last_name: string | null }): string | null {
  const name = [user.first_name, user.last_name].filter(Boolean).join(' ').trim();
  return name || null;
}

/** Tracks authentication and the driver application gate for the root router. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [fullName, setFullName] = useState<string | null>(null);
  const [mustChangePassword, setMustChangePassword] = useState(false);
  const [accountRole, setAccountRole] = useState<string | null>(null);
  const [applicationStatus, setApplicationStatus] = useState<ApplicationStatus>('unknown');
  const [applicationDetails, setApplicationDetails] = useState<ApplicationStatusResponse | null>(null);
  const [applicationDetailsReceivedAt, setApplicationDetailsReceivedAt] = useState<number | null>(null);
  const applicationStatusRef = useRef<ApplicationStatus>('unknown');
  const sessionCounter = useRef(0);
  const isAuthenticatedRef = useRef(false);
  const skipImmediateApplicationPoll = useRef(false);

  const updateApplicationStatus = useCallback((next: ApplicationStatus) => {
    applicationStatusRef.current = next;
    setApplicationStatus(next);
  }, []);

  const signOut = useCallback(async () => {
    sessionCounter.current += 1;
    isAuthenticatedRef.current = false;
    try {
      await logoutDriverRequest();
    } catch {
      // Local sign-out must complete even if SecureStore cannot clear the token.
    } finally {
      setFullName(null);
      setMustChangePassword(false);
      setAccountRole(null);
      updateApplicationStatus('unknown');
      setApplicationDetails(null);
      setApplicationDetailsReceivedAt(null);
      skipImmediateApplicationPoll.current = false;
      setIsAuthenticated(false);
    }
  }, [updateApplicationStatus]);

  const fetchApplicationStatus = useCallback(async (): Promise<ApplicationStatus | null> => {
    const requestSession = sessionCounter.current;
    const keepKnownStatusAfterFailure = (): ApplicationStatus => {
      const current = applicationStatusRef.current;
      if (current === 'pending' || current === 'rejected' || current === 'approved') {
        return current;
      }
      updateApplicationStatus('error');
      return 'error';
    };

    try {
      const response = await getMyApplicationStatus();
      if (requestSession !== sessionCounter.current) return null;
      const next = isKnownApplicationStatus(response?.application_status)
        ? response.application_status
        : keepKnownStatusAfterFailure();
      if (isKnownApplicationStatus(response?.application_status)) {
        setApplicationDetails(response);
        setApplicationDetailsReceivedAt(Date.now());
        updateApplicationStatus(next);
      }
      return next;
    } catch (error) {
      if (requestSession !== sessionCounter.current) return null;
      if (isSessionRevoked(error)) {
        await signOut();
        throw error;
      }
      return keepKnownStatusAfterFailure();
    }
  }, [signOut, updateApplicationStatus]);

  const refreshUser = useCallback(async () => {
    const requestSession = sessionCounter.current;
    try {
      const user = await getCurrentUser();
      if (requestSession !== sessionCounter.current) return false;
      setFullName(userFullName(user));
      setMustChangePassword(Boolean(user.must_change_password));
      const role = typeof user?.role === 'string' && user.role.trim() ? user.role : null;
      setAccountRole(role);

      if (!role) {
        updateApplicationStatus('error');
      } else if (role !== 'driver') {
        updateApplicationStatus('approved');
      } else if (applicationStatusRef.current !== 'approved') {
        if (skipImmediateApplicationPoll.current) {
          skipImmediateApplicationPoll.current = false;
        } else {
          await fetchApplicationStatus();
        }
      }
      return Boolean(user.must_change_password);
    } catch (error) {
      if (requestSession !== sessionCounter.current) return false;
      if (isSessionRevoked(error)) {
        await signOut();
      } else if (applicationStatusRef.current === 'unknown') {
        updateApplicationStatus('error');
      }
      throw error;
    }
  }, [fetchApplicationStatus, signOut, updateApplicationStatus]);

  const retryApplicationStatus = useCallback(async () => {
    try {
      await refreshUser();
    } catch {
      // The root retry screen remains visible; the next retry or poll can recover.
    }
  }, [refreshUser]);

  const refreshApplicationStatus = useCallback(
    () => fetchApplicationStatus(),
    [fetchApplicationStatus],
  );

  useEffect(() => registerApplicationStatusHandler((next) => {
    if (isAuthenticatedRef.current) updateApplicationStatus(next);
  }), [updateApplicationStatus]);

  useEffect(() => {
    let mounted = true;
    sessionCounter.current += 1;
    const restoreSessionId = sessionCounter.current;

    const restoreSession = async () => {
      try {
        const token = await getStoredToken();
        if (!token || restoreSessionId !== sessionCounter.current) return;

        const user = await getCurrentUser();
        if (restoreSessionId !== sessionCounter.current) return;
        const role = typeof user?.role === 'string' && user.role.trim() ? user.role : null;
        let nextApplicationStatus: ApplicationStatus = role && role !== 'driver' ? 'approved' : 'error';
        if (role === 'driver') {
          try {
            nextApplicationStatus = (await fetchApplicationStatus()) ?? 'error';
          } catch (error) {
            if (isSessionRevoked(error)) return;
            nextApplicationStatus = 'error';
          }
        }

        if (mounted && restoreSessionId === sessionCounter.current) {
          setFullName(userFullName(user));
          setMustChangePassword(Boolean(user.must_change_password));
          setAccountRole(role);
          updateApplicationStatus(nextApplicationStatus);
          skipImmediateApplicationPoll.current = isKnownApplicationStatus(nextApplicationStatus);
          isAuthenticatedRef.current = true;
          setIsAuthenticated(true);
        }
      } catch (error) {
        if (restoreSessionId !== sessionCounter.current) return;
        if (isSessionRevoked(error)) {
          await signOut();
        } else if (mounted) {
          // The driver app only stores driver sessions. A failed /auth/me must
          // fail closed and show retry instead of briefly exposing tabs.
          setAccountRole(null);
          updateApplicationStatus('error');
          isAuthenticatedRef.current = true;
          setIsAuthenticated(true);
        }
      } finally {
        if (mounted) setIsLoading(false);
      }
    };

    void restoreSession();
    return () => {
      mounted = false;
    };
  }, [fetchApplicationStatus, signOut, updateApplicationStatus]);

  useEffect(() => {
    if (!isAuthenticated) return;

    const checkAccountStatus = async () => {
      try {
        await refreshUser();
      } catch {
        // Keep the session through temporary connectivity failures.
      }
    };

    void checkAccountStatus();
    const interval = setInterval(() => {
      void checkAccountStatus();
    }, SESSION_CHECK_INTERVAL_MS);
    const appStateSubscription = AppState.addEventListener('change', (nextState) => {
      if (nextState === 'active') void checkAccountStatus();
    });

    return () => {
      clearInterval(interval);
      appStateSubscription.remove();
    };
  }, [isAuthenticated, refreshUser]);

  const signIn = (
    name?: string | null,
    requirePasswordChange = false,
    role: string | null = 'driver',
    nextApplicationStatus: ApplicationStatus = 'unknown',
  ) => {
    sessionCounter.current += 1;
    isAuthenticatedRef.current = true;
    setFullName(name ?? null);
    setMustChangePassword(requirePasswordChange);
    setAccountRole(role);
    updateApplicationStatus(nextApplicationStatus);
    skipImmediateApplicationPoll.current = isKnownApplicationStatus(nextApplicationStatus);
    setIsAuthenticated(true);
  };

  const completePasswordChange = () => setMustChangePassword(false);
  const isDriver = accountRole === 'driver';
  const canAccessDriverApp = applicationStatus === 'approved';

  return (
    <AuthContext.Provider value={{
      isAuthenticated,
      isLoading,
      fullName,
      mustChangePassword,
      accountRole,
      isDriver,
      applicationStatus,
      applicationDetails,
      applicationDetailsReceivedAt,
      canAccessDriverApp,
      signIn,
      completePasswordChange,
      refreshUser,
      retryApplicationStatus,
      refreshApplicationStatus,
      signOut,
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return ctx;
}
