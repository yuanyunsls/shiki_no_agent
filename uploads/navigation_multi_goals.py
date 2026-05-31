#!/usr/bin/env python2
#coding: utf-8
import rospy
import math
import actionlib
import serial
import time
from std_msgs.msg import String
from actionlib_msgs.msg import *
from move_base_msgs.msg import MoveBaseAction, MoveBaseGoal
from nav_msgs.msg import Path
from geometry_msgs.msg import PoseWithCovarianceStamped
from tf_conversions import transformations
from math import pi
from std_msgs.msg import String
import sys
reload(sys)
sys.setdefaultencoding('utf-8')
import os
from ar_track_alvar_msgs.msg import AlvarMarkers
from geometry_msgs.msg import Twist
from geometry_msgs.msg import Point, Twist
import serial
import time
from std_msgs.msg import String
# 设置串口和波特率
serialPort = "/dev/shoot"
baudRate = 9600
# 打开串口
ser = serial.Serial(port=serialPort, baudrate=baudRate, parity="N", bytesize=8, stopbits=1)
id = 255
flog0 = None
flog1 = None
flog3 = None
flog4 = None
count = 0
time = 0
move_flog = 0
Yaw_th = 0.0073  #能射中的情况下x的像素
Min_y = -0.42  #靶子下边框高度，视频55min
Max_y = -0.37  #靶子上边框高度
ar_flog=255
case = 255
case1 = 255
case2 = 255
case3 = 255
num2=0
num3=0
class navigation_demo:
    def __init__(self):
        self.set_pose_pub = rospy.Publisher('/initialpose', PoseWithCovarianceStamped, queue_size=5)
        self.arrive_pub = rospy.Publisher('/voiceWords',String,queue_size=10)
        self.sub = rospy.Subscriber('/ar_pose_marker', AlvarMarkers, self.ar_cb)
        self.find_sub = rospy.Subscriber('/object_position', Point, self.find_cb)
        self.move_base = actionlib.SimpleActionClient("move_base", MoveBaseAction)
        self.move_base.wait_for_server(rospy.Duration(60))
        self.pub = rospy.Publisher('/cmd_vel', Twist, queue_size=1000)

    def end(self):
        global time
        msg = Twist()
        msg.linear.x = -0.275
        msg.linear.y = -0.112
        msg.linear.z = 0.0
        msg.angular.x = 0.0
        msg.angular.y = 0.0
        msg.angular.z = 0.0
        while(time <= 50):
            self.pub.publish(msg)
            rospy.sleep(0.1)
            time = time + 1

    #AR标记消息的回调函数
    def ar_cb(self, data):
        global id
        global flog,qr_x,msg,ar_flog,ar_x,point_msg,ar_x_abs,flog4,ar_x_0_abs,ar_y_0,Min_y,Max_y,case,num2,num3
        # 初始化变量
        ar_x_0 = None
        ar_y_0 = None
        ar_x_0_abs = 0
        
        #获取所有AR标记
        ar_markers = data
        #遍历接收到的所有AR标记
        for marker in data.markers:
            #print ('射击7')
            #如果AR标记的ID为4
            if marker.id == 4 and case == 1:
                #获取AR标记的x坐标
                ar_x_0 = marker.pose.pose.position.x
                #加一个y坐标帮助旋转靶射击
                ar_y_0 = marker.pose.pose.position.y   
                print ('x:%.4f,y:%.4f\n'%(ar_x_0,ar_y_0))             
                #获取AR标记的x坐标的绝对值
                ar_x_0_abs = abs(ar_x_0)
                #如果AR标记的x坐标的绝对值大于等于Yaw阈值
                if ar_x_0_abs >= Yaw_th:
                    #创建一个Twist类型的消息
                    msg = Twist()
                    #根据AR标志的x偏移量控制机器人旋转
                    msg.angular.z = -1 * ar_x_0
                    #发布Twist消息
                    self.pub.publish(msg)
                else:
                    if ar_y_0 <= Max_y and ar_y_0>=Min_y :
                        #发送射击指令
                        ser.write(b'\x55\x01\x12\x00\x00\x00\x01\x69')
                        print ('射击5')
                        rospy.sleep(0.08)
                        #发送停止射击指令
                        ser.write(b'\x55\x01\x11\x00\x00\x00\x01\x68')
                        rospy.sleep(0.08)
                        ser.write(b'\x55\x01\x12\x00\x00\x00\x01\x69')
                        print ('射击5')
                        rospy.sleep(0.08)
                        #发送停止射击指令
                        ser.write(b'\x55\x01\x11\x00\x00\x00\x01\x68')
                        num2=num2+1
                        print(num2)
                        if num2==1:
                            # 修正位置：添加break语句，防止后续逻辑干扰
                            break
            
            # 检查ID为2的标记（在for循环内部）
            if marker.id == 7 and case == 2:
                #获取AR标记的x坐标
                ar_x_0 = marker.pose.pose.position.x
                #加一个y坐标帮助旋转靶射击
                ar_y_0 = marker.pose.pose.position.y   
                #获取AR标记的x坐标的绝对值
                ar_x_0_abs = abs(ar_x_0)
                # 修正位置：添加break语句，防止后续逻辑干扰
                break
        
        # 修正位置：重新组织逻辑，确保ID为2的标记处理独立于ID为4的标记
        if case == 7 and ar_x_0 is not None:
            print (ar_x_0_abs)  
            #如果AR标记的x坐标的绝对值大于等于Yaw阈值
            if ar_x_0_abs >= 0.01:
                #创建一个Twist类型的消息
                msg = Twist()
                #根据AR标志的x偏移量控制机器人旋转
                msg.angular.z = -1 * ar_x_0
                #发布Twist消息
                self.pub.publish(msg)
            else :
                #发送射击指令
                ser.write(b'\x55\x01\x12\x00\x00\x00\x01\x69')
                print ('射击6')
                rospy.sleep(0.08)
                #发送停止射击指令
                ser.write(b'\x55\x01\x11\x00\x00\x00\x01\x68')
                rospy.sleep(0.08)
                ser.write(b'\x55\x01\x12\x00\x00\x00\x01\x69')
                print ('射击6')
                rospy.sleep(0.08)
                #发送停止射击指令
                ser.write(b'\x55\x01\x11\x00\x00\x00\x01\x68')
                rospy.sleep(2)
                num3=num3+1
                print(num3)
                if num3==1:
                    self.end()                      
                    rospy.sleep(2) 
                    case = 3

    # /object_position话题的回调函数
    def find_cb(self, data):
        global id
        global flog0, flog1, count, move_flog,point_msg,case
        id = 255
        #case = 1
        # 获取接收到的Point消息
        point_msg = data
        # 计算目标点与图像中心的偏差
        flog0 = point_msg.x - 325
        # 计算偏差的绝对值
        flog1 = abs(flog0)
	
        # 如果偏差的绝对值大于0.5
        if abs(flog1) > 8 and point_msg.z == 72 and case == 0:
            print(point_msg.x)
            # 创建一个Twist消息
            msg = Twist()
            # 设置消息的角速度为偏差乘以0.01
            msg.angular.z = -0.01 * flog0
            # 发布Twist消息
            self.pub.publish(msg)
        # 如果偏差的绝对值小于等于0.5
        elif abs(flog1) <=8 and point_msg.z == 72 and case == 0:
            print(point_msg.x)
            # 发送射击指令
            ser.write(b'\x55\x01\x12\x00\x00\x00\x01\x69')
            print ('射击')
            # 等待0.1秒
            rospy.sleep(0.08)
            # 发送停止射击指令
            ser.write(b'\x55\x01\x11\x00\x00\x00\x01\x68')
            # 修正位置：添加导航到任务点2的调用
            self.goto(goals[1])
            rospy.sleep(2)
            case = 1
            # 修正位置：添加导航到任务点3的调用
            self.goto(goals[2])
            rospy.sleep(2)
            case = 2 

    def set_pose(self, p):
        if self.move_base is None:
            return False

        x, y, th = p

        pose = PoseWithCovarianceStamped()
        pose.header.stamp = rospy.Time.now()
        pose.header.frame_id = 'map'
        pose.pose.pose.position.x = x
        pose.pose.pose.position.y = y
        q = transformations.quaternion_from_euler(0.0, 0.0, th/180.0*pi)
        pose.pose.pose.orientation.x = q[0]
        pose.pose.pose.orientation.y = q[1]
        pose.pose.pose.orientation.z = q[2]
        pose.pose.pose.orientation.w = q[3]

        self.set_pose_pub.publish(pose)
        return True

    def _done_cb(self, status, result):
        rospy.loginfo("navigation done! status:%d result:%s"%(status, result))
        #arrive_str = "arrived to traget point"
        #self.arrive_pub.publish(arrive_str)

    def _active_cb(self):
        rospy.loginfo("[Navi] navigation has be actived")

    def _feedback_cb(self, feedback):
        msg = feedback
        #rospy.loginfo("[Navi] navigation feedback\r\n%s"%feedback)

    def goto(self, p):
        rospy.loginfo("[Navi] goto %s"%p)
        #arrive_str = "going to next point"
        #self.arrive_pub.publish(arrive_str)
        goal = MoveBaseGoal()

        goal.target_pose.header.frame_id = 'map'
        goal.target_pose.header.stamp = rospy.Time.now()
        goal.target_pose.pose.position.x = p[0]
        goal.target_pose.pose.position.y = p[1]
        q = transformations.quaternion_from_euler(0.0, 0.0, p[2]/180.0*pi)
        goal.target_pose.pose.orientation.x = q[0]
        goal.target_pose.pose.orientation.y = q[1]
        goal.target_pose.pose.orientation.z = q[2]
        goal.target_pose.pose.orientation.w = q[3]

        self.move_base.send_goal(goal, self._done_cb, self._active_cb, self._feedback_cb)
        result = self.move_base.wait_for_result(rospy.Duration(60))
        if not result:
            self.move_base.cancel_goal()
            rospy.loginfo("Timed out achieving goal")
        else:
            state = self.move_base.get_state()
            if state == GoalStatus.SUCCEEDED:
                rospy.loginfo("reach goal %s succeeded!"%p)
        return True

    def cancel(self):
        self.move_base.cancel_all_goals()
        return True

if __name__ == "__main__":
    rospy.init_node('navigation_demo',anonymous=True)
    goalListX = rospy.get_param('~goalListX', '2.0, 2.0,2.0')
    goalListY = rospy.get_param('~goalListY', '2.0, 4.0,2.0')
    goalListYaw = rospy.get_param('~goalListYaw', '0, 90.0,2.0')

    goals = [[float(x), float(y), float(yaw)] for (x, y, yaw) in zip(goalListX.split(","),goalListY.split(","),goalListYaw.split(","))]
    print ('Please 1 to continue: ')
    input = raw_input()
    print (goals)
    r = rospy.Rate(1)
    r.sleep()
    navi = navigation_demo()
    #navi.goto([0,0,0])  #导航点1
    navi.goto(goals[0])  #导航点1
    rospy.sleep(2)
    case = 0
    #navi.goto(goals[2]) #导航点2
    #rospy.sleep(2)
    #case = 2            #变量置换
    while not rospy.is_shutdown():
          r.sleep()
