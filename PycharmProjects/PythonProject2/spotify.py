from spotipy.oauth2 import SpotifyClientCredentials
import spotipy
import pandas as pd
import matplotlib.pyplot as plt
import re
import mysql.connector
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up client credentials from environment variables
sp = spotipy.Spotify(auth_manager=SpotifyClientCredentials(
    client_id=os.getenv('SPOTIFY_CLIENT_ID'),
    client_secret=os.getenv('SPOTIFY_CLIENT_SECRET')
))


def setup_database():
    """Setup database and table automatically"""
    try:
        # Connect without database
        connection = mysql.connector.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            user=os.getenv('DB_USER', 'root'),
            password=os.getenv('DB_PASSWORD')
        )
        cursor = connection.cursor()

        # Create database
        cursor.execute("CREATE DATABASE IF NOT EXISTS spotify_db")
        cursor.execute("USE spotify_db")

        # Create table
        create_table_query = """
        CREATE TABLE IF NOT EXISTS spotify_tracks (
            id INT AUTO_INCREMENT PRIMARY KEY,
            track_name VARCHAR(255) NOT NULL,
            artist VARCHAR(255) NOT NULL,
            album VARCHAR(255),
            popularity INT,
            duration_minutes DECIMAL(5,2),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
        cursor.execute(create_table_query)
        cursor.close()
        connection.close()

        print("✅ Database and table setup completed successfully")

        # Reconnect with database
        return mysql.connector.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            user=os.getenv('DB_USER', 'root'),
            password=os.getenv('DB_PASSWORD'),
            database='spotify_db'
        )

    except mysql.connector.Error as e:
        print(f"❌ Database setup failed: {e}")
        return None


def get_db_connection():
    """Create database connection and setup if needed"""
    try:
        connection = mysql.connector.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            user=os.getenv('DB_USER', 'root'),
            password=os.getenv('DB_PASSWORD'),
            database=os.getenv('DB_NAME', 'spotify_db')
        )
        return connection
    except mysql.connector.Error as e:
        if "Unknown database" in str(e):
            # Database doesn't exist, create it
            return setup_database()
        else:
            raise e


def process_tracks_from_file(file_path):
    """Process multiple tracks from a file containing URLs"""
    connection = get_db_connection()
    if connection is None:
        print("❌ Could not establish database connection")
        return []

    cursor = connection.cursor()
    all_tracks_data = []

    try:
        with open(file_path, 'r') as file:
            track_urls = file.readlines()

        for track_url in track_urls:
            track_url = track_url.strip()
            if not track_url:
                continue

            try:
                track_id = re.search(r'track/([a-zA-Z0-9]+)', track_url).group(1)
                track = sp.track(track_id)

                track_data = {
                    'Track Name': track['name'],
                    'Artist': track['artists'][0]['name'],
                    'Album': track['album']['name'],
                    'Popularity': track['popularity'],
                    'Duration(minutes)': round(track['duration_ms'] / 60000, 2)
                }

                all_tracks_data.append(track_data)

                # Insert into database
                insert_query = """
                INSERT INTO spotify_tracks(track_name, artist, album, popularity, duration_minutes)
                VALUES (%s, %s, %s, %s, %s)
                """
                cursor.execute(insert_query, (
                    track_data['Track Name'],
                    track_data['Artist'],
                    track_data['Album'],
                    track_data['Popularity'],
                    track_data['Duration(minutes)']
                ))
                connection.commit()
                print(f"✓ Inserted: {track_data['Track Name']} by {track_data['Artist']}")

            except Exception as e:
                print(f"✗ Error processing {track_url}: {e}")
                continue

    finally:
        cursor.close()
        connection.close()

    return all_tracks_data


def create_visualizations(tracks_data):
    """Create visualizations for the tracks data"""
    if not tracks_data:
        print("No data to visualize")
        return None

    df = pd.DataFrame(tracks_data)

    # Create visualizations
    plt.figure(figsize=(15, 5))

    # Popularity comparison
    plt.subplot(1, 3, 1)
    track_names = [f"{track['Track Name'][:10]}..." if len(track['Track Name']) > 10 else track['Track Name'] for track
                   in tracks_data]
    popularities = [track['Popularity'] for track in tracks_data]
    plt.bar(track_names, popularities, color='skyblue')
    plt.title('Track Popularity')
    plt.xticks(rotation=45)
    plt.ylabel('Popularity Score')

    # Duration comparison
    plt.subplot(1, 3, 2)
    durations = [track['Duration(minutes)'] for track in tracks_data]
    plt.bar(track_names, durations, color='lightgreen')
    plt.title('Track Duration')
    plt.xticks(rotation=45)
    plt.ylabel('Duration (minutes)')

    # Popularity vs Duration scatter
    plt.subplot(1, 3, 3)
    plt.scatter(durations, popularities, alpha=0.6, color='coral')
    plt.title('Popularity vs Duration')
    plt.xlabel('Duration (minutes)')
    plt.ylabel('Popularity Score')

    plt.tight_layout()
    plt.savefig('spotify_analysis.png', dpi=300, bbox_inches='tight')
    plt.show()

    return df


if __name__ == "__main__":
    print("🎵 Spotify Track Analysis Started...")

    # Process tracks
    tracks_data = process_tracks_from_file('track_urls.txt')

    # Create visualizations and DataFrame
    if tracks_data:
        df = create_visualizations(tracks_data)

        # Save to CSV
        df.to_csv('spotify_tracks_data.csv', index=False)
        print(f"\n✅ Processed {len(tracks_data)} tracks successfully!")
        print("📊 Data saved to 'spotify_tracks_data.csv'")
        print("📈 Visualization saved to 'spotify_analysis.png'")
    else:
        print("❌ No tracks were processed successfully")