import mysql.connector
from mysql.connector import pooling
import hashlib
from datetime import datetime
from books_data import BOOKS_LIBRARY
from config import MYSQL_CONFIG

class Database:
    def __init__(self):
        try:
            self.connection_pool = mysql.connector.pooling.MySQLConnectionPool(**MYSQL_CONFIG)
            self.init_database()
        except mysql.connector.Error as err:
            print(f"Ошибка подключения к MySQL: {err}")
            raise
        
    def get_connection(self):
        return self.connection_pool.get_connection()
    
    def init_database(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT COUNT(*) as count FROM books")
            result = cursor.fetchone()
            
            if result[0] == 0:
                for book in BOOKS_LIBRARY:
                    cursor.execute('''
                        INSERT INTO books (title, author, content, pages, description, pdf_file)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    ''', (
                        book['title'],
                        book['author'],
                        book.get('content', ''),
                        book['pages'],
                        book.get('description', ''),
                        book.get('pdf_file', None)
                    ))
                conn.commit()
                print(f"Added {len(BOOKS_LIBRARY)} books to database")
        finally:
            cursor.close()
            conn.close()
    
    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()
    
    def register_user(self, username, password):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            hashed_password = self.hash_password(password)
            cursor.execute(
                "INSERT INTO users (username, password) VALUES (%s, %s)",
                (username, hashed_password)
            )
            conn.commit()
            user_id = cursor.lastrowid
            return {'success': True, 'user_id': user_id}
        except mysql.connector.IntegrityError:
            return {'success': False, 'error': 'User already exists'}
        finally:
            cursor.close()
            conn.close()
    
    def login_user(self, username, password):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            hashed_password = self.hash_password(password)
            cursor.execute(
                "SELECT * FROM users WHERE username = %s AND password = %s",
                (username, hashed_password)
            )
            user = cursor.fetchone()
            
            if user:
                return {
                    'success': True,
                    'user': {
                        'id': user['id'],
                        'username': user['username']
                    }
                }
            return {'success': False, 'error': 'Invalid credentials'}
        finally:
            cursor.close()
            conn.close()
    
    def get_all_books(self):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("SELECT * FROM books")
            return cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
    
    def get_available_books(self):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("""
                SELECT b.* FROM books b
                WHERE b.id NOT IN (SELECT book_id FROM user_books)
            """)
            return cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
    
    def get_user_books(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("""
                SELECT b.*, ub.acquired_at FROM books b
                JOIN user_books ub ON b.id = ub.book_id
                WHERE ub.user_id = %s
            """, (user_id,))
            return cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
    
    def take_book(self, user_id, book_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                "SELECT COUNT(*) FROM user_books WHERE book_id = %s",
                (book_id,)
            )
            if cursor.fetchone()[0] > 0:
                return False, "Book is already taken"
            
            cursor.execute(
                "SELECT COUNT(*) FROM user_books WHERE user_id = %s",
                (user_id,)
            )
            if cursor.fetchone()[0] >= 8:
                return False, "You already have maximum books (8)"
            
            cursor.execute(
                "INSERT INTO user_books (user_id, book_id) VALUES (%s, %s)",
                (user_id, book_id)
            )
            conn.commit()
            return True, "Book successfully taken"
        except Exception as e:
            conn.rollback()
            return False, str(e)
        finally:
            cursor.close()
            conn.close()
    
    def return_book(self, user_id, book_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                "DELETE FROM user_books WHERE user_id = %s AND book_id = %s",
                (user_id, book_id)
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            cursor.close()
            conn.close()
    
    def get_book_content(self, book_id):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("SELECT * FROM books WHERE id = %s", (book_id,))
            return cursor.fetchone()
        finally:
            cursor.close()
            conn.close()
    
    def get_users_for_trade(self, current_user_id):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("""
                SELECT DISTINCT u.id, u.username,
                    (SELECT COUNT(*) FROM user_books WHERE user_id = u.id) as book_count
                FROM users u
                WHERE u.id != %s
                AND EXISTS (SELECT 1 FROM user_books WHERE user_id = u.id)
            """, (current_user_id,))
            return cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
    
    def get_all_users_with_books(self, current_user_id):
        return self.get_users_for_trade(current_user_id)
    
    def get_user_books_for_trade(self, user_id):
        return self.get_user_books(user_id)
    
    def create_trade_offer(self, from_user_id, to_user_id, offered_book_id, requested_book_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT INTO trade_offers (from_user_id, to_user_id, offered_book_id, requested_book_id)
                VALUES (%s, %s, %s, %s)
            """, (from_user_id, to_user_id, offered_book_id, requested_book_id))
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"Error creating offer: {e}")
            return False
        finally:
            cursor.close()
            conn.close()
    
    def get_incoming_offers(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("""
                SELECT 
                    t.id,
                    u.username as from_username,
                    b1.title as offered_book_title,
                    b1.author as offered_book_author,
                    b2.title as requested_book_title,
                    b2.author as requested_book_author,
                    t.status,
                    t.offered_book_id,
                    t.requested_book_id,
                    t.from_user_id
                FROM trade_offers t
                JOIN users u ON t.from_user_id = u.id
                JOIN books b1 ON t.offered_book_id = b1.id
                JOIN books b2 ON t.requested_book_id = b2.id
                WHERE t.to_user_id = %s
                ORDER BY t.created_at DESC
            """, (user_id,))
            return cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
    
    def get_outgoing_offers(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("""
                SELECT 
                    t.id,
                    u.username as to_username,
                    b1.title as offered_book_title,
                    b1.author as offered_book_author,
                    b2.title as requested_book_title,
                    b2.author as requested_book_author,
                    t.status
                FROM trade_offers t
                JOIN users u ON t.to_user_id = u.id
                JOIN books b1 ON t.offered_book_id = b1.id
                JOIN books b2 ON t.requested_book_id = b2.id
                WHERE t.from_user_id = %s
                ORDER BY t.created_at DESC
            """, (user_id,))
            return cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
    
    def get_pending_offers(self, user_id):
        return self.get_incoming_offers(user_id)
    
    def get_sent_offers(self, user_id):
        return self.get_outgoing_offers(user_id)
    
    def accept_trade(self, offer_id, user_id):
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("""
                SELECT * FROM trade_offers 
                WHERE id = %s AND to_user_id = %s AND status = 'pending'
            """, (offer_id, user_id))
            offer = cursor.fetchone()
            
            if not offer:
                return False
            
            cursor.execute(
                "UPDATE user_books SET user_id = %s WHERE user_id = %s AND book_id = %s",
                (offer['to_user_id'], offer['from_user_id'], offer['offered_book_id'])
            )
            cursor.execute(
                "UPDATE user_books SET user_id = %s WHERE user_id = %s AND book_id = %s",
                (offer['from_user_id'], offer['to_user_id'], offer['requested_book_id'])
            )
            
            cursor.execute(
                "UPDATE trade_offers SET status = 'accepted' WHERE id = %s",
                (offer_id,)
            )
            
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"Error accepting trade: {e}")
            return False
        finally:
            cursor.close()
            conn.close()
    
    def reject_trade(self, offer_id, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                UPDATE trade_offers 
                SET status = 'rejected' 
                WHERE id = %s AND to_user_id = %s AND status = 'pending'
            """, (offer_id, user_id))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            cursor.close()
            conn.close()
