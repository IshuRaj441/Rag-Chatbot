import asyncio
import json
import re
import tempfile
import os
from typing import Dict, Any
import yt_dlp
import instaloader
import whisper
from datetime import datetime


async def extract_youtube_metadata(url: str) -> Dict[str, Any]:
    """
    Extract metadata from YouTube video using yt-dlp.
    
    Args:
        url: YouTube video URL
        
    Returns:
        Dictionary with VideoMeta fields
    """
    ydl_opts = {
        "quiet": True,
        "skip_download": True,
        "writeinfojson": False,
        "extract_flat": False,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            # Extract basic metadata
            title = info.get("title", "Unknown Title")
            uploader = info.get("uploader", "Unknown Creator")
            view_count = info.get("view_count", 0)
            like_count = info.get("like_count", 0)
            comment_count = info.get("comment_count", 0)
            upload_date = info.get("upload_date", "")
            duration = info.get("duration", 0)
            tags = info.get("tags", [])
            description = info.get("description", "")
            
            # Try to get channel follower count
            channel_follower_count = info.get("channel_follower_count", 0)
            
            # Format upload date if available
            if upload_date and len(upload_date) == 8:
                # Convert YYYYMMDD to ISO format
                upload_date_iso = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}"
            else:
                upload_date_iso = datetime.now().isoformat()[:10]
            
            # Calculate engagement rate
            engagement_rate = round((like_count + comment_count) / max(view_count, 1) * 100, 4)
            
            # Extract hashtags from description
            hashtags = re.findall(r"#\w+", description)
            hashtags = [tag[1:] for tag in hashtags[:10]]  # Limit to 10 hashtags
            
            return {
                "title": title[:200],  # Truncate if too long
                "creator": uploader,
                "follower_count": channel_follower_count,
                "views": view_count,
                "likes": like_count,
                "comments": comment_count,
                "hashtags": hashtags,
                "upload_date": upload_date_iso,
                "duration_seconds": duration,
                "engagement_rate": engagement_rate,
                "description": description[:500]  # Keep for context
            }
            
    except Exception as e:
        print(f"Error extracting YouTube metadata: {e}")
        # Return fallback metadata
        return {
            "title": "YouTube Video",
            "creator": "Unknown Creator",
            "follower_count": 0,
            "views": 0,
            "likes": 0,
            "comments": 0,
            "hashtags": [],
            "upload_date": datetime.now().isoformat()[:10],
            "duration_seconds": 0,
            "engagement_rate": 0.0,
            "description": "",
            "metadata_source": "estimated"
        }


async def extract_instagram_metadata(url: str) -> Dict[str, Any]:
    """
    Extract metadata from Instagram Reel using instaloader.
    
    Args:
        url: Instagram Reel URL
        
    Returns:
        Dictionary with VideoMeta fields
    """
    try:
        # Extract shortcode from URL
        shortcode_match = re.search(r"instagram\.com/(?:reel|p)/([A-Za-z0-9_-]+)", url)
        if not shortcode_match:
            raise ValueError("Invalid Instagram URL format")
        
        shortcode = shortcode_match.group(1)
        
        # Initialize instaloader
        L = instaloader.Instaloader()
        
        # Try to load post
        post = instaloader.Post.from_shortcode(L.context, shortcode)
        
        # Extract metadata
        title = post.caption[:100] if post.caption else "Instagram Reel"
        owner_username = post.owner_username
        video_view_count = post.video_view_count if hasattr(post, 'video_view_count') else 0
        likes = post.likes if hasattr(post, 'likes') else 0
        comments = post.comments if hasattr(post, 'comments') else 0
        date = post.date_utc.isoformat() if post.date_utc else datetime.now().isoformat()
        video_duration = post.video_duration if hasattr(post, 'video_duration') else 0
        
        # Extract hashtags from caption
        hashtags = re.findall(r"#\w+", post.caption) if post.caption else []
        hashtags = [tag[1:] for tag in hashtags[:10]]  # Limit to 10 hashtags
        
        # Get follower count from profile
        profile = instaloader.Profile.from_username(L.context, owner_username)
        follower_count = profile.followers
        
        # Calculate engagement rate
        engagement_rate = round((likes + comments) / max(video_view_count, 1) * 100, 4)
        
        return {
            "title": title,
            "creator": owner_username,
            "follower_count": follower_count,
            "views": video_view_count,
            "likes": likes,
            "comments": comments,
            "hashtags": hashtags,
            "upload_date": date,
            "duration_seconds": int(video_duration) if video_duration else 0,
            "engagement_rate": engagement_rate,
            "caption": post.caption[:500] if post.caption else ""  # Keep for context
        }
        
    except Exception as e:
        print(f"Error extracting Instagram metadata: {e}")
        # Return fallback metadata
        return {
            "title": "Instagram Reel",
            "creator": "instagram_user",
            "follower_count": 0,
            "views": 0,
            "likes": 0,
            "comments": 0,
            "hashtags": [],
            "upload_date": datetime.now().isoformat()[:10],
            "duration_seconds": 0,
            "engagement_rate": 0.0,
            "caption": "",
            "metadata_source": "estimated"
        }


async def transcribe_video(url: str, video_id: str) -> str:
    """
    Download audio from video URL and transcribe using Whisper.
    
    Args:
        url: Video URL (YouTube or Instagram)
        video_id: Unique identifier for the video
        
    Returns:
        Transcribed text
    """
    # Create temp directory for audio files
    temp_dir = tempfile.gettempdir()
    audio_path = os.path.join(temp_dir, f"{video_id}.mp3")
    
    try:
        # Download audio using yt-dlp
        ydl_opts = {
            "format": "bestaudio",
            "outtmpl": os.path.join(temp_dir, f"{video_id}.%(ext)s"),
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
            }],
            "quiet": True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        # Load Whisper model
        print(f"Loading Whisper model for {video_id}...")
        model = whisper.load_model("base")
        
        # Transcribe audio
        print(f"Transcribing {video_id}...")
        result = model.transcribe(audio_path)
        transcript = result["text"]
        
        # Clean up temp file
        try:
            os.remove(audio_path)
        except:
            pass
            
        return transcript
        
    except Exception as e:
        print(f"Error transcribing video {video_id}: {e}")
        
        # Clean up temp file if it exists
        try:
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except:
            pass
            
        # Return empty transcript on error
        return f"[Transcription failed for {video_id}: {str(e)}]"
    
    finally:
        # Ensure cleanup
        try:
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except:
            pass


# Test functions
if __name__ == "__main__":
    # Test the functions
    async def test():
        # Test with a sample YouTube URL
        youtube_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        print("Testing YouTube metadata extraction...")
        youtube_meta = await extract_youtube_metadata(youtube_url)
        print(f"YouTube Metadata: {json.dumps(youtube_meta, indent=2)}")
        
        # Test with a sample Instagram URL (this will likely fail without login)
        instagram_url = "https://www.instagram.com/reel/Cxample123/"
        print("\nTesting Instagram metadata extraction...")
        instagram_meta = await extract_instagram_metadata(instagram_url)
        print(f"Instagram Metadata: {json.dumps(instagram_meta, indent=2)}")
        
        # Note: Transcription test would require actual video download
        # print("\nTesting transcription...")
        # transcript = await transcribe_video(youtube_url, "test_video")
        # print(f"Transcript sample: {transcript[:200]}...")
    
    asyncio.run(test())