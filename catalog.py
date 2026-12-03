"""
Seed song catalogue. Energy/valence values are approximate audio-feature style
estimates (0-1) used to build the mood-to-music mapping; replace with values from
a music API (e.g. Spotify audio features) for production.
"""

# (title, artist, genre, language, duration_sec, energy, valence, year)
SONGS = [
    # ---------- English: Pop ----------
    ("Happy", "Pharrell Williams", "Pop", "English", 233, 0.82, 0.96, 2013),
    ("Shake It Off", "Taylor Swift", "Pop", "English", 219, 0.80, 0.94, 2014),
    ("Uptown Funk", "Mark Ronson ft. Bruno Mars", "Pop", "English", 270, 0.89, 0.93, 2014),
    ("Can't Stop the Feeling!", "Justin Timberlake", "Pop", "English", 236, 0.83, 0.70, 2016),
    ("Good as Hell", "Lizzo", "Pop", "English", 159, 0.89, 0.48, 2016),
    ("Levitating", "Dua Lipa", "Pop", "English", 203, 0.83, 0.92, 2020),
    ("Blinding Lights", "The Weeknd", "Pop", "English", 200, 0.73, 0.33, 2019),
    ("Someone Like You", "Adele", "Pop", "English", 285, 0.32, 0.29, 2011),
    ("Fix You", "Coldplay", "Rock", "English", 295, 0.42, 0.12, 2005),
    ("Let Her Go", "Passenger", "Acoustic", "English", 252, 0.47, 0.24, 2012),
    ("The Night We Met", "Lord Huron", "Indie", "English", 208, 0.37, 0.10, 2015),
    ("Say Something", "A Great Big World", "Pop", "English", 229, 0.15, 0.09, 2013),
    ("Lovely", "Billie Eilish & Khalid", "Pop", "English", 200, 0.30, 0.12, 2018),
    ("Weightless", "Marconi Union", "Ambient", "Instrumental", 485, 0.08, 0.20, 2011),
    ("Here Comes the Sun", "The Beatles", "Rock", "English", 185, 0.54, 0.69, 1969),
    ("Three Little Birds", "Bob Marley & The Wailers", "Reggae", "English", 180, 0.51, 0.95, 1977),
    ("Don't Worry Be Happy", "Bobby McFerrin", "Acoustic", "English", 294, 0.18, 0.75, 1988),
    ("Banana Pancakes", "Jack Johnson", "Acoustic", "English", 191, 0.27, 0.66, 2005),
    ("Better Together", "Jack Johnson", "Acoustic", "English", 207, 0.36, 0.68, 2005),
    ("Riptide", "Vance Joy", "Indie", "English", 204, 0.73, 0.51, 2013),
    ("Electric Feel", "MGMT", "Indie", "English", 229, 0.81, 0.56, 2007),
    ("Breathe Me", "Sia", "Pop", "English", 273, 0.34, 0.08, 2004),
    # ---------- English: Rock / Metal ----------
    ("Numb", "Linkin Park", "Rock", "English", 185, 0.86, 0.24, 2003),
    ("In the End", "Linkin Park", "Rock", "English", 216, 0.86, 0.40, 2000),
    ("Killing in the Name", "Rage Against the Machine", "Rock", "English", 314, 0.93, 0.21, 1992),
    ("Smells Like Teen Spirit", "Nirvana", "Rock", "English", 301, 0.91, 0.72, 1991),
    ("Enter Sandman", "Metallica", "Metal", "English", 331, 0.97, 0.38, 1991),
    ("Thunderstruck", "AC/DC", "Rock", "English", 292, 0.89, 0.43, 1990),
    ("Believer", "Imagine Dragons", "Rock", "English", 204, 0.78, 0.67, 2017),
    ("Eye of the Tiger", "Survivor", "Rock", "English", 245, 0.86, 0.55, 1982),
    ("Stronger", "Kanye West", "Hip-Hop", "English", 312, 0.72, 0.49, 2007),
    ("Lose Yourself", "Eminem", "Hip-Hop", "English", 326, 0.74, 0.06, 2002),
    ("Till I Collapse", "Eminem", "Hip-Hop", "English", 297, 0.85, 0.10, 2002),
    ("HUMBLE.", "Kendrick Lamar", "Hip-Hop", "English", 177, 0.62, 0.42, 2017),
    # ---------- English: EDM ----------
    ("Titanium", "David Guetta ft. Sia", "EDM", "English", 245, 0.79, 0.30, 2011),
    ("Wake Me Up", "Avicii", "EDM", "English", 247, 0.78, 0.64, 2013),
    ("Levels", "Avicii", "EDM", "Instrumental", 200, 0.89, 0.46, 2011),
    ("Animals", "Martin Garrix", "EDM", "Instrumental", 303, 0.93, 0.04, 2013),
    ("Lean On", "Major Lazer & DJ Snake", "EDM", "English", 176, 0.81, 0.58, 2015),
    # ---------- Lo-fi / Ambient / Classical / Jazz ----------
    ("Clair de Lune", "Claude Debussy", "Classical", "Instrumental", 300, 0.04, 0.17, 1905),
    ("Gymnopédie No.1", "Erik Satie", "Classical", "Instrumental", 196, 0.02, 0.24, 1888),
    ("Canon in D", "Johann Pachelbel", "Classical", "Instrumental", 360, 0.12, 0.40, 1680),
    ("Spring (The Four Seasons)", "Antonio Vivaldi", "Classical", "Instrumental", 211, 0.33, 0.62, 1725),
    ("Nuvole Bianche", "Ludovico Einaudi", "Classical", "Instrumental", 357, 0.12, 0.16, 2004),
    ("Experience", "Ludovico Einaudi", "Classical", "Instrumental", 315, 0.25, 0.10, 2013),
    ("River Flows in You", "Yiruma", "Classical", "Instrumental", 187, 0.15, 0.30, 2001),
    ("Take Five", "The Dave Brubeck Quartet", "Jazz", "Instrumental", 324, 0.27, 0.59, 1959),
    ("So What", "Miles Davis", "Jazz", "Instrumental", 562, 0.20, 0.41, 1959),
    ("What a Wonderful World", "Louis Armstrong", "Jazz", "English", 139, 0.18, 0.33, 1967),
    ("Fly Me to the Moon", "Frank Sinatra", "Jazz", "English", 148, 0.30, 0.63, 1964),
    ("Snowman", "WYS", "Lo-fi", "Instrumental", 160, 0.25, 0.45, 2019),
    ("Coffee", "beabadoobee", "Lo-fi", "English", 128, 0.25, 0.35, 2017),
    ("Sunset Lover", "Petit Biscuit", "Lo-fi", "Instrumental", 238, 0.45, 0.25, 2015),
    ("Bloom", "The Paper Kites", "Acoustic", "English", 215, 0.18, 0.28, 2010),
    # ---------- Hindi / Bollywood ----------
    ("Kal Ho Naa Ho", "Sonu Nigam", "Bollywood", "Hindi", 321, 0.40, 0.35, 2003),
    ("Channa Mereya", "Arijit Singh", "Bollywood", "Hindi", 289, 0.40, 0.17, 2016),
    ("Tum Hi Ho", "Arijit Singh", "Bollywood", "Hindi", 262, 0.36, 0.18, 2013),
    ("Agar Tum Saath Ho", "Arijit Singh & Alka Yagnik", "Bollywood", "Hindi", 341, 0.30, 0.15, 2015),
    ("Kun Faya Kun", "A.R. Rahman", "Sufi", "Hindi", 473, 0.32, 0.30, 2011),
    ("Iktara", "Kavita Seth", "Indie", "Hindi", 256, 0.30, 0.25, 2009),
    ("Ilahi", "Arijit Singh", "Bollywood", "Hindi", 229, 0.67, 0.70, 2013),
    ("Badtameez Dil", "Benny Dayal", "Bollywood", "Hindi", 252, 0.90, 0.85, 2013),
    ("London Thumakda", "Labh Janjua", "Bollywood", "Hindi", 230, 0.88, 0.92, 2014),
    ("Gallan Goodiyaan", "Shankar Mahadevan", "Bollywood", "Hindi", 300, 0.85, 0.90, 2015),
    ("Zinda", "Siddharth Mahadevan", "Bollywood", "Hindi", 210, 0.82, 0.45, 2013),
    ("Chak De India", "Sukhwinder Singh", "Bollywood", "Hindi", 291, 0.88, 0.70, 2007),
    ("Kar Har Maidaan Fateh", "Sukhwinder Singh", "Bollywood", "Hindi", 312, 0.80, 0.42, 2018),
    ("Malang", "Ved Sharma", "Bollywood", "Hindi", 266, 0.84, 0.55, 2020),
    ("Kabira", "Tochi Raina & Rekha Bhardwaj", "Bollywood", "Hindi", 223, 0.32, 0.38, 2013),
    ("Phir Se Ud Chala", "Mohit Chauhan", "Bollywood", "Hindi", 271, 0.55, 0.58, 2011),
    ("Kho Gaye Hum Kahan", "Prateek Kuhad", "Indie", "Hindi", 217, 0.30, 0.45, 2015),
    ("Cold/Mess", "Prateek Kuhad", "Indie", "English", 241, 0.28, 0.22, 2018),
    ("Mann Mera", "Gajendra Verma", "Indie", "Hindi", 230, 0.50, 0.48, 2014),
    ("Apna Time Aayega", "Ranveer Singh & DIVINE", "Hip-Hop", "Hindi", 189, 0.83, 0.48, 2019),
    # ---------- Kannada ----------
    ("Belageddu", "Vijay Prakash", "Sandalwood", "Kannada", 270, 0.70, 0.80, 2016),
    ("Bombe Helutaite", "Vijay Prakash", "Sandalwood", "Kannada", 264, 0.45, 0.50, 2017),
    ("Ninnindale", "Sonu Nigam", "Sandalwood", "Kannada", 281, 0.42, 0.40, 2014),
    ("Anisuthide", "Sonu Nigam", "Sandalwood", "Kannada", 308, 0.38, 0.35, 2006),
    ("Salaam Rocky Bhai", "Vijay Prakash", "Sandalwood", "Kannada", 201, 0.92, 0.55, 2018),
    ("Tagaru Banthu Tagaru", "Anthony Daasan", "Sandalwood", "Kannada", 219, 0.90, 0.65, 2018),
    ("Kanna Muchhe Kaade Goode", "Ananya Bhat", "Folk", "Kannada", 230, 0.30, 0.30, 2016),
    ("Mungaru Maleye", "Sonu Nigam", "Sandalwood", "Kannada", 320, 0.40, 0.50, 2006),
    # ---------- Tamil ----------
    ("Why This Kolaveri Di", "Dhanush", "Kollywood", "Tamil", 249, 0.70, 0.80, 2011),
    ("Rowdy Baby", "Dhanush & Dhee", "Kollywood", "Tamil", 284, 0.86, 0.88, 2018),
    ("Vaathi Coming", "Anirudh Ravichander", "Kollywood", "Tamil", 229, 0.92, 0.75, 2020),
    ("Kannalane", "K.S. Chithra", "Kollywood", "Tamil", 360, 0.25, 0.42, 1995),
    ("Munbe Vaa", "Shreya Ghoshal", "Kollywood", "Tamil", 362, 0.30, 0.45, 2006),
    ("Ennodu Nee Irundhaal", "Sid Sriram", "Kollywood", "Tamil", 336, 0.35, 0.20, 2015),
]

# Target (valence, energy) of music that fits / helps each mood
MOOD_TARGETS = {
    "happy": (0.85, 0.72),
    "sad": (0.18, 0.30),
    "stressed": (0.45, 0.18),   # calming, low-arousal music
    "angry": (0.30, 0.90),      # cathartic, high energy
    "relaxed": (0.55, 0.25),
    "energetic": (0.65, 0.90),
    "neutral": (0.55, 0.50),
}

GENRE_BONUS = {
    ("stressed", "Classical"): 0.15, ("stressed", "Lo-fi"): 0.15, ("stressed", "Ambient"): 0.2,
    ("relaxed", "Jazz"): 0.1, ("relaxed", "Lo-fi"): 0.1, ("relaxed", "Acoustic"): 0.1,
    ("angry", "Metal"): 0.15, ("angry", "Rock"): 0.1, ("energetic", "EDM"): 0.1,
    ("sad", "Bollywood"): 0.05, ("happy", "Reggae"): 0.05,
}
