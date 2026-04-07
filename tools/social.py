"""Social media tool — Twitter/X posting and analytics."""

import tweepy
from loguru import logger
from config.settings import (
    TWITTER_API_KEY, TWITTER_API_SECRET,
    TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET,
)


class TwitterTool:
    """Post content to Twitter/X and track engagement."""

    def __init__(self):
        self.client = None
        self._init_client()

    def _init_client(self):
        """Initialize Tweepy client."""
        if all([TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET]):
            try:
                self.client = tweepy.Client(
                    consumer_key=TWITTER_API_KEY,
                    consumer_secret=TWITTER_API_SECRET,
                    access_token=TWITTER_ACCESS_TOKEN,
                    access_token_secret=TWITTER_ACCESS_SECRET,
                )
                logger.info("Twitter client initialized")
            except Exception as e:
                logger.warning(f"Twitter init failed: {e}")
        else:
            logger.info("Twitter credentials not set — running in simulation mode")

    async def post(self, text: str) -> dict:
        """Post a single tweet."""
        if not self.client:
            return {"simulated": True, "text": text[:280], "id": "sim_tweet_001"}

        try:
            response = self.client.create_tweet(text=text[:280])
            return {
                "id": response.data["id"],
                "text": text[:280],
                "url": f"https://twitter.com/i/web/status/{response.data['id']}",
            }
        except Exception as e:
            logger.error(f"Tweet failed: {e}")
            return {"error": str(e), "text": text[:280]}

    async def post_thread(self, tweets: list[str]) -> list[dict]:
        """Post a thread (series of tweets)."""
        results = []
        reply_to = None

        for i, tweet_text in enumerate(tweets):
            if not self.client:
                results.append({"simulated": True, "index": i, "text": tweet_text[:280]})
                continue

            try:
                kwargs = {"text": tweet_text[:280]}
                if reply_to:
                    kwargs["in_reply_to_tweet_id"] = reply_to

                response = self.client.create_tweet(**kwargs)
                reply_to = response.data["id"]
                results.append({
                    "id": response.data["id"],
                    "index": i,
                    "text": tweet_text[:280],
                })
            except Exception as e:
                logger.error(f"Thread tweet {i} failed: {e}")
                results.append({"error": str(e), "index": i})

        return results

    async def get_metrics(self, tweet_id: str) -> dict:
        """Get engagement metrics for a tweet."""
        if not self.client:
            return {"simulated": True, "likes": 0, "retweets": 0, "impressions": 0}

        try:
            tweet = self.client.get_tweet(
                tweet_id,
                tweet_fields=["public_metrics"]
            )
            metrics = tweet.data.public_metrics
            return {
                "likes": metrics["like_count"],
                "retweets": metrics["retweet_count"],
                "replies": metrics["reply_count"],
                "impressions": metrics.get("impression_count", 0),
            }
        except Exception as e:
            return {"error": str(e)}
