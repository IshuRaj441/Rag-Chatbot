import React from 'react';

const VideoCard = ({ meta, label }) => {
  // Format number with K/M suffixes
  const formatNumber = (num) => {
    if (num >= 1000000) {
      return (num / 1000000).toFixed(1) + 'M';
    }
    if (num >= 1000) {
      return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
  };

  // Format duration from seconds to MM:SS
  const formatDuration = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  // Get engagement rate color
  const getEngagementColor = (rate) => {
    if (rate > 5) return 'bg-green-100 text-green-800 border-green-300';
    if (rate >= 2) return 'bg-yellow-100 text-yellow-800 border-yellow-300';
    return 'bg-red-100 text-red-800 border-red-300';
  };

  // Skeleton loader
  if (!meta) {
    return (
      <div className="bg-white rounded-xl shadow-lg p-6 mb-6 border border-gray-200 animate-pulse">
        <div className="flex justify-between items-center mb-4">
          <div className="h-6 bg-gray-200 rounded w-24"></div>
          <div className="h-6 bg-gray-200 rounded w-16"></div>
        </div>
        <div className="h-4 bg-gray-200 rounded w-3/4 mb-2"></div>
        <div className="h-4 bg-gray-200 rounded w-1/2 mb-4"></div>
        <div className="flex items-center mb-4">
          <div className="h-8 w-8 bg-gray-200 rounded-full mr-2"></div>
          <div className="h-4 bg-gray-200 rounded w-32"></div>
        </div>
        <div className="grid grid-cols-3 gap-4 mb-4">
          {[1, 2, 3].map(i => (
            <div key={i} className="text-center">
              <div className="h-6 bg-gray-200 rounded w-full mb-1"></div>
              <div className="h-3 bg-gray-200 rounded w-16 mx-auto"></div>
            </div>
          ))}
        </div>
        <div className="h-8 bg-gray-200 rounded w-32 mb-4"></div>
        <div className="flex flex-wrap gap-2 mb-4">
          {[1, 2, 3, 4, 5].map(i => (
            <div key={i} className="h-6 bg-gray-200 rounded w-16"></div>
          ))}
        </div>
        <div className="flex justify-between">
          <div className="h-4 bg-gray-200 rounded w-24"></div>
          <div className="h-4 bg-gray-200 rounded w-16"></div>
        </div>
      </div>
    );
  }

  const {
    video_id,
    title,
    creator,
    follower_count,
    views,
    likes,
    comments,
    hashtags,
    upload_date,
    duration_seconds,
    engagement_rate
  } = meta;

  const engagementColor = getEngagementColor(engagement_rate);
  const videoColor = video_id === 'A' ? 'bg-blue-100 text-blue-800 border-blue-300' : 'bg-purple-100 text-purple-800 border-purple-300';

  return (
    <div className="bg-white rounded-xl shadow-lg p-6 mb-6 border border-gray-200 hover:shadow-xl transition-shadow duration-300">
      {/* Header with label and video ID */}
      <div className="flex justify-between items-center mb-4">
        <div className="flex items-center">
          <span className={`px-3 py-1 rounded-full text-sm font-semibold border ${videoColor}`}>
            {label}
          </span>
          <span className="ml-2 text-sm text-gray-500">({video_id === 'A' ? 'YouTube' : 'Instagram'})</span>
        </div>
        <div className={`px-3 py-1 rounded-full text-sm font-semibold border ${engagementColor}`}>
          {engagement_rate.toFixed(2)}% Engagement
        </div>
      </div>

      {/* Title */}
      <h3 className="text-lg font-bold text-gray-900 mb-3 line-clamp-2" title={title}>
        {title}
      </h3>

      {/* Creator info */}
      <div className="flex items-center mb-4">
        <div className="w-8 h-8 rounded-full bg-gradient-to-r from-blue-500 to-purple-500 flex items-center justify-center text-white font-bold mr-2">
          {creator.charAt(0).toUpperCase()}
        </div>
        <div>
          <p className="font-medium text-gray-900">{creator}</p>
          <p className="text-sm text-gray-600">{formatNumber(follower_count)} followers</p>
        </div>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="text-center p-3 bg-gray-50 rounded-lg">
          <p className="text-2xl font-bold text-gray-900">{formatNumber(views)}</p>
          <p className="text-sm text-gray-600">Views</p>
        </div>
        <div className="text-center p-3 bg-gray-50 rounded-lg">
          <p className="text-2xl font-bold text-gray-900">{formatNumber(likes)}</p>
          <p className="text-sm text-gray-600">Likes</p>
        </div>
        <div className="text-center p-3 bg-gray-50 rounded-lg">
          <p className="text-2xl font-bold text-gray-900">{formatNumber(comments)}</p>
          <p className="text-sm text-gray-600">Comments</p>
        </div>
      </div>

      {/* Hashtags */}
      <div className="mb-6">
        <p className="text-sm font-medium text-gray-700 mb-2">Hashtags</p>
        <div className="flex flex-wrap gap-2">
          {hashtags.slice(0, 5).map((tag, index) => (
            <span
              key={index}
              className="px-3 py-1 bg-blue-50 text-blue-700 rounded-full text-sm font-medium"
            >
              #{tag}
            </span>
          ))}
          {hashtags.length > 5 && (
            <span className="px-3 py-1 bg-gray-100 text-gray-600 rounded-full text-sm font-medium">
              +{hashtags.length - 5} more
            </span>
          )}
          {hashtags.length === 0 && (
            <span className="px-3 py-1 bg-gray-100 text-gray-500 rounded-full text-sm font-medium">
              No hashtags
            </span>
          )}
        </div>
      </div>

      {/* Footer */}
      <div className="flex justify-between items-center pt-4 border-t border-gray-200">
        <div className="text-sm text-gray-600">
          <span className="font-medium">Uploaded:</span> {new Date(upload_date).toLocaleDateString()}
        </div>
        <div className="text-sm text-gray-600">
          <span className="font-medium">Duration:</span> {formatDuration(duration_seconds)}
        </div>
      </div>
    </div>
  );
};

export default VideoCard;