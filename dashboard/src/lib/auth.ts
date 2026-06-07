import { GoogleAuthProvider, signInWithPopup } from "firebase/auth";

import { auth } from "./firebase";

export const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({ prompt: "select_account" });

export async function signInWithGoogle(): Promise<void> {
  await signInWithPopup(auth, googleProvider);
}

export function friendlyAuthError(message: string): string {
  if (message.includes("auth/invalid-credential")) {
    return "Invalid email or password.";
  }
  if (message.includes("auth/email-already-in-use")) {
    return "An account with this email already exists. Try signing in.";
  }
  if (message.includes("auth/weak-password")) {
    return "Password must be at least 6 characters.";
  }
  if (message.includes("auth/popup-closed-by-user")) {
    return "Google sign-in was cancelled.";
  }
  if (message.includes("auth/popup-blocked")) {
    return "Popup blocked. Allow popups for this site and try again.";
  }
  return message.replace(/^Firebase: Error \(auth\/[^)]+\)\.\s?/, "");
}
