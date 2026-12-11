# LifeSaver BD

## ১) অনলাইন ডেটাবেস (Supabase, ফ্রি)
1. supabase.com এ অ্যাকাউন্ট খুলে New project বানান।
2. SQL Editor এ `supabase_setup.sql` এর লেখা পেস্ট করে Run দিন।
3. Project Settings > API থেকে `Project URL` ও `anon public` key কপি করুন।
4. `main.py` এর উপরে `SUPABASE_URL` ও `SUPABASE_KEY` এ বসান।

## ২) APK বানানো (পিসি ছাড়াই, GitHub দিয়ে)
1. github.com এ নতুন repository বানিয়ে এই সব ফাইল আপলোড করুন (`.github` ফোল্ডারসহ)।
2. Actions ট্যাব > Build APK > Run workflow।
3. ১০-২০ মিনিট পর run এর নিচে Artifacts থেকে `lifesaver-bd-apk` ডাউনলোড করুন।

## পিসিতে বানাতে চাইলে
    pip install flet
    flet build apk
