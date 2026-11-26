#!/usr/bin/env python
from datetime import datetime, timezone, timedelta
import unittest
from app import create_app, db
from unittest.mock import patch, MagicMock
from app.models import User, Post, Task
from config import Config


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite://'
    ELASTICSEARCH_URL = None
    WTF_CSRF_ENABLED = False


class UserModelCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_password_hashing(self):
        u = User(username='susan', email='susan@example.com')
        u.set_password('cat')
        self.assertFalse(u.check_password('dog'))
        self.assertTrue(u.check_password('cat'))

    def test_avatar(self):
        u = User(username='john', email='john@example.com')
        self.assertEqual(u.avatar(128), ('https://www.gravatar.com/avatar/'
                                         'd4c74594d841139328695756648b6bd6'
                                         '?d=identicon&s=128'))

    def test_follow(self):
        u1 = User(username='john', email='john@example.com')
        u2 = User(username='susan', email='susan@example.com')
        db.session.add(u1)
        db.session.add(u2)
        db.session.commit()
        following = db.session.scalars(u1.following.select()).all()
        followers = db.session.scalars(u2.followers.select()).all()
        self.assertEqual(following, [])
        self.assertEqual(followers, [])

        u1.follow(u2)
        db.session.commit()
        self.assertTrue(u1.is_following(u2))
        self.assertEqual(u1.following_count(), 1)
        self.assertEqual(u2.followers_count(), 1)
        u1_following = db.session.scalars(u1.following.select()).all()
        u2_followers = db.session.scalars(u2.followers.select()).all()
        self.assertEqual(u1_following[0].username, 'susan')
        self.assertEqual(u2_followers[0].username, 'john')

        u1.unfollow(u2)
        db.session.commit()
        self.assertFalse(u1.is_following(u2))
        self.assertEqual(u1.following_count(), 0)
        self.assertEqual(u2.followers_count(), 0)

    def test_follow_posts(self):
        # create four users
        u1 = User(username='john', email='john@example.com')
        u2 = User(username='susan', email='susan@example.com')
        u3 = User(username='mary', email='mary@example.com')
        u4 = User(username='david', email='david@example.com')
        db.session.add_all([u1, u2, u3, u4])

        # create four posts
        now = datetime.now(timezone.utc)
        p1 = Post(body="post from john", author=u1,
                  timestamp=now + timedelta(seconds=1))
        p2 = Post(body="post from susan", author=u2,
                  timestamp=now + timedelta(seconds=4))
        p3 = Post(body="post from mary", author=u3,
                  timestamp=now + timedelta(seconds=3))
        p4 = Post(body="post from david", author=u4,
                  timestamp=now + timedelta(seconds=2))
        db.session.add_all([p1, p2, p3, p4])
        db.session.commit()

        # setup the followers
        u1.follow(u2)  # john follows susan
        u1.follow(u4)  # john follows david
        u2.follow(u3)  # susan follows mary
        u3.follow(u4)  # mary follows david
        db.session.commit()

        # check the following posts of each user
        f1 = db.session.scalars(u1.following_posts()).all()
        f2 = db.session.scalars(u2.following_posts()).all()
        f3 = db.session.scalars(u3.following_posts()).all()
        f4 = db.session.scalars(u4.following_posts()).all()
        self.assertEqual(f1, [p2, p4, p1])
        self.assertEqual(f2, [p2, p3])
        self.assertEqual(f3, [p3, p4])
        self.assertEqual(f4, [p4])


class TaskCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.user = User(username='susan', email='susan@example.com')
        self.user.set_password('cat')
        db.session.add(self.user)
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def fake_queue(self, job_id='job-1'):
        job = MagicMock(spec=['id'])
        job.id = job_id
        queue = MagicMock()
        queue.enqueue.return_value = job
        return queue

    def test_launch_task_enqueues_correct_function(self):
        self.app.task_queue = self.fake_queue()
        task = self.user.launch_task('export_posts', 'Exporting posts...')
        db.session.commit()
        self.app.task_queue.enqueue.assert_called_once_with(
            'app.tasks.export_posts', self.user.id)
        self.assertEqual(task.id, 'job-1')
        self.assertFalse(task.complete)

    def test_tasks_in_progress(self):
        self.app.task_queue = self.fake_queue()
        self.user.launch_task('export_posts', 'Exporting posts...')
        db.session.commit()
        self.assertIsNotNone(self.user.get_task_in_progress('export_posts'))
        self.assertEqual(len(list(self.user.get_tasks_in_progress())), 1)
        task = db.session.get(Task, 'job-1')
        task.complete = True
        db.session.commit()
        self.assertIsNone(self.user.get_task_in_progress('export_posts'))
        self.assertEqual(len(list(self.user.get_tasks_in_progress())), 0)

    def test_progress_is_100_when_job_missing(self):
        task = Task(id='missing', name='export_posts', user=self.user)
        db.session.add(task)
        db.session.commit()
        with patch('rq.job.Job.fetch',
                   side_effect=__import__('rq').exceptions.NoSuchJobError):
            self.assertEqual(task.get_progress(), 100)

    def test_export_posts_route(self):
        self.app.task_queue = self.fake_queue()
        client = self.app.test_client()
        client.post('/auth/login', data={'username': 'susan',
                                         'password': 'cat'})
        r = client.get('/export_posts')
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers['Location'].endswith('/user/susan'))
        self.assertIsNotNone(self.user.get_task_in_progress('export_posts'))
        # second request must not start another task
        client.get('/export_posts')
        self.assertEqual(self.app.task_queue.enqueue.call_count, 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
