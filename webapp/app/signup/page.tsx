'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { Eye, EyeOff } from 'lucide-react';
import { 
  createUserWithEmailAndPassword, 
  signInWithPopup, 
  GoogleAuthProvider,
  updateProfile
} from 'firebase/auth';
import { auth } from '@/firebase/firebaseClient';
import { MarkdownModal } from '@/components/ui/MarkdownModal';

export default function SignUpPage() {
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [showTerms, setShowTerms] = useState(false);
  const [showPrivacy, setShowPrivacy] = useState(false);
  
  const router = useRouter();

  const handleSignUp = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      const userCredential = await createUserWithEmailAndPassword(auth, email, password);
      // Set display name
      await updateProfile(userCredential.user, {
        displayName: `${firstName} ${lastName}`
      });
      router.push('/');
    } catch (err: any) {
      setError(err.message || 'Failed to create account');
      setLoading(false);
    }
  };

  const handleGoogleSignIn = async () => {
    const provider = new GoogleAuthProvider();
    try {
      await signInWithPopup(auth, provider);
      router.push('/');
    } catch (err: any) {
      setError(err.message || 'Failed to sign in with Google');
    }
  };

  return (
    <div className="min-h-screen bg-[#111111] flex items-center justify-center p-4 md:p-8 font-body">
      <div className="max-w-6xl w-full flex flex-col lg:flex-row items-center justify-between gap-12 lg:gap-24">
        
        {/* Left Side - Brand Content */}
        <div className="w-full lg:w-1/2 text-white space-y-8">
          <div className="relative w-40 h-12">
            <Image 
                src="/genuity-logo-white.png" 
                alt="Genuity" 
                fill
                className="object-contain object-left"
                priority
            />
          </div>
          
          <p className="text-xl text-neutral-400 max-w-md leading-relaxed">
            Join us and experience the future of synthetic data generation.
          </p>

          {/* Abstract Art */}
          <div className="relative w-full max-w-lg aspect-square">
             <Image 
                src="/signup-abstract.png" 
                alt="Abstract Art" 
                fill
                className="object-contain"
                priority
             />
          </div>
        </div>

        {/* Right Side - Signup Card */}
        <div className="w-full lg:w-[500px] bg-white rounded-[40px] shadow-2xl overflow-hidden p-8 md:p-12 text-neutral-900">
          <div className="space-y-6">
            <div>
              <h2 className="text-3xl font-bold mb-2">Sign up now</h2>
              <p className="text-sm text-neutral-500">
                Already have an account? <Link href="/login" className="text-blue-600 font-semibold hover:underline">Log in</Link>
              </p>
            </div>

            {error && (
              <div className="p-3 bg-red-50 border border-red-100 text-red-600 text-sm rounded-xl">
                {error}
              </div>
            )}

            <form onSubmit={handleSignUp} className="space-y-5">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-neutral-500 uppercase ml-1">First name</label>
                  <input 
                    type="text" 
                    required
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="w-full px-4 py-3 rounded-2xl border border-neutral-200 bg-neutral-50 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition-all text-sm"
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-neutral-500 uppercase ml-1">Last name</label>
                  <input 
                    type="text" 
                    required
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="w-full px-4 py-3 rounded-2xl border border-neutral-200 bg-neutral-50 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition-all text-sm"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-neutral-500 uppercase ml-1">Email Id</label>
                <input 
                  type="email" 
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-4 py-3 rounded-2xl border border-neutral-200 bg-neutral-50 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition-all text-sm"
                  placeholder="name@company.com"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-neutral-500 uppercase ml-1">Password</label>
                <div className="relative">
                  <input 
                    type={showPassword ? "text" : "password"} 
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full px-4 py-3 rounded-2xl border border-neutral-200 bg-neutral-50 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition-all text-sm pr-12"
                  />
                  <button 
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-4 top-1/2 -translate-y-1/2 text-neutral-400 hover:text-neutral-600 transition-colors"
                  >
                    {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                  </button>
                </div>
                <p className="text-[10px] text-neutral-400 leading-tight mt-1 ml-1">
                  Use 8 or more characters with a mix of letters, numbers & symbols
                </p>
              </div>

              <div className="space-y-4 pt-2">
                <div className="flex items-start gap-3">
                  <div className="flex items-center h-5">
                    <input
                      id="terms"
                      type="checkbox"
                      required
                      className="w-4 h-4 rounded border-neutral-300 text-violet-600 focus:ring-violet-500 cursor-pointer"
                    />
                  </div>

                  <div className="text-xs text-neutral-500 leading-normal">
                    <span>By creating an account, I agree to our </span>

                    <button
                      type="button"
                      onClick={() => setShowTerms(true)}
                      className="underline font-medium text-neutral-600 hover:text-violet-600 cursor-pointer"
                    >
                      Terms of use
                    </button>

                    <span> and </span>

                    <button
                      type="button"
                      onClick={() => setShowPrivacy(true)}
                      className="underline font-medium text-neutral-600 hover:text-violet-600 cursor-pointer"
                    >
                      Privacy Policy
                    </button>
                  </div>
                </div>

                <div className="flex items-start gap-3 group">
                  <div className="flex items-center h-5">
                    <input 
                      id="marketing"
                      type="checkbox" 
                      className="w-4 h-4 rounded border-neutral-300 text-violet-600 focus:ring-violet-500 cursor-pointer" 
                    />
                  </div>
                  <label htmlFor="marketing" className="text-xs text-neutral-500 leading-normal cursor-pointer hover:text-neutral-700 transition-colors">
                    By creating an account, I am also consenting to receive SMS messages and emails, including product new feature updates, events, and marketing promotions.
                  </label>
                </div>
              </div>

              <button 
                type="submit" 
                disabled={loading}
                className="w-full bg-[#5D7BFF] hover:bg-[#4A69FF] text-white font-bold py-4 rounded-2xl shadow-lg shadow-blue-500/20 transition-all mt-4 active:scale-[0.98] disabled:opacity-70 disabled:cursor-not-allowed"
              >
                {loading ? 'Creating account...' : 'Sign up'}
              </button>
            </form>

            <div className="relative my-6 text-center">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-neutral-100"></div>
              </div>
              <span className="relative px-3 text-xs text-neutral-400 bg-white">OR</span>
            </div>

            <button 
              onClick={handleGoogleSignIn}
              type="button"
              className="w-full flex items-center justify-center gap-3 border border-neutral-200 py-3.5 rounded-2xl hover:bg-neutral-50 transition-all font-semibold text-neutral-700"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24">
                <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/>
                <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
                <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z" fill="#FBBC05"/>
                <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
              </svg>
              Sign up with Google
            </button>
          </div>
        </div>

      </div>
      
      {/* Modals */}
      <MarkdownModal 
        isOpen={showTerms} 
        onClose={() => setShowTerms(false)} 
        title="Terms of Use" 
        fileName="TERMS_AND_CONDITIONS.md" 
      />
      <MarkdownModal 
        isOpen={showPrivacy} 
        onClose={() => setShowPrivacy(false)} 
        title="Privacy Policy" 
        fileName="PRIVACY_POLICY.md" 
      />
    </div>
  );
}
