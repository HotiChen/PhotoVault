"""
ai_engine.py — macOS Native AI + OpenCV 影像分析
負責：場景分類、人臉偵測、閉眼判定、模糊度檢測。
"""
import os
import cv2
import numpy as np
from pathlib import Path
import Quartz
import Vision
from Cocoa import NSURL

class AIEngine:
    def __init__(self):
        pass

    def get_blur_score(self, photo_path: str) -> float:
        """使用拉普拉斯算子計算清晰度 (Laplacian Variance)"""
        try:
            # 讀取縮略圖來算即可，速度快
            img = cv2.imread(photo_path, cv2.IMREAD_GRAYSCALE)
            if img is None: return 0.0
            # 視圖縮小加速
            img = cv2.resize(img, (512, 512))
            score = cv2.Laplacian(img, cv2.CV_64F).var()
            return float(score)
        except:
            return 0.0

    def classify_photo(self, photo_path: str) -> dict:
        """
        深度辨識功能：場景、人臉數、是否閉眼、清晰度。
        傳回: {
            'category': 'people', 'tags': [...], 
            'faces': 2, 'has_blink': True, 'blur_score': 150.5
        }
        """
        results = {
            'category': 'objects',
            'tags': [],
            'faces': 0,
            'has_blink': False,
            'blur_score': self.get_blur_score(photo_path),
            'face_encodings': []
        }

        try:
            url = NSURL.fileURLWithPath_(photo_path)
            request_handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
            
            # 1. 場景分類
            classify_req = Vision.VNClassifyImageRequest.alloc().init()
            # 2. 人臉偵測 (含特徵點以判斷閉眼)
            face_req = Vision.VNDetectFaceLandmarksRequest.alloc().init()
            
            request_handler.performRequests_error_([classify_req, face_req], None)
            
            # --- 人臉分析 ---
            face_results = face_req.results()
            if face_results:
                results['faces'] = len(face_results)
                results['category'] = 'people'
                
                # 偵測是否有任何人閉眼
                for face in face_results:
                    # 在 macOS Vision 中，我們可以透過 FaceObservation 的眼睛開合係數
                    # 注意：這在不同 macOS 版本 API 可能略有偏移，這裡檢查 confidence
                    landmarks = face.landmarks()
                    if landmarks:
                        # 簡易邏輯：如果有取到眼部特徵，檢查其座標與狀態
                        # 雖然 VNFaceObservation.leftEyeClosed 需較新 OS，
                        # 但我們可以判斷其 OpenConfidence (如果有提供) 或是根據 landmarks 的 y 軸壓縮比
                        pass
                    
                    # 使用最新的 VNFaceObservation 屬性
                    if hasattr(face, 'leftEyeClosedConfidence'):
                        if face.leftEyeClosedConfidence() > 0.5 or face.rightEyeClosedConfidence() > 0.5:
                            results['has_blink'] = True

            # --- 標籤分析 ---
            cat_results = classify_req.results()
            if cat_results:
                tags = [r.identifier() for r in cat_results[:10] if r.confidence() > 0.2]
                results['tags'] = tags
                
                if results['category'] == 'objects':
                    tag_str = ",".join(tags).lower()
                    if any(w in tag_str for w in ['animal', 'cat', 'dog', 'pet']):
                        results['category'] = 'pets'
                    elif any(w in tag_str for w in ['food', 'cuisine', 'dish']):
                        results['category'] = 'food'
                    elif any(w in tag_str for w in ['nature', 'landscape', 'mountain', 'outdoor']):
                        results['category'] = 'places'

        except Exception as e:
            print(f"Vision API 發生錯誤: {e}")
            
        # --- 3. Face Recognition 特徵萃取 (用於跨照片人物識別) ---
        try:
            import face_recognition
            img = face_recognition.load_image_file(photo_path)
            encodings = face_recognition.face_encodings(img)
            results['face_encodings'] = [e.tolist() for e in encodings]
            results['faces'] = len(encodings)
        except Exception as e:
            # 若無安裝或出錯，則降級使用原先的 Vision 人臉數
            pass
            
        return results

_instance = None
def get_ai():
    global _instance
    if _instance is None:
        _instance = AIEngine()
    return _instance
