import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAuth } from '@/hooks/useAuth';

export default function ApplicationStatusScreen() {
  const { applicationStatus, signOut } = useAuth();
  const rejected = applicationStatus === 'rejected';

  return (
    <SafeAreaView style={styles.screen}>
      <View style={styles.card}>
        <Text style={styles.title}>{rejected ? 'Application rejected' : 'Application pending'}</Text>
        <Pressable accessibilityRole="button" onPress={() => void signOut()} style={styles.button}>
          <Text style={styles.buttonText}>Log out</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 22, backgroundColor: '#D3DFEA' },
  card: { width: '100%', maxWidth: 420, alignItems: 'center', padding: 26, borderRadius: 10, backgroundColor: '#FFFFFF' },
  title: { color: '#111111', fontFamily: 'Poppins_600SemiBold', fontSize: 19, textAlign: 'center' },
  button: { marginTop: 24, paddingHorizontal: 26, paddingVertical: 12, borderRadius: 6, backgroundColor: '#00A99D' },
  buttonText: { color: '#FFFFFF', fontFamily: 'Poppins_500Medium', fontSize: 14 },
});
