# main.py runs after boot.py
import wifi
import matrix
from time import sleep

# Only connect to wifi when main.py is first executed, and
# not when importing
#
if __name__ == "__main__":

    # Set up LED display:
    m = matrix.matrix
    m.init()
    m.clear_all()
    m.pixel_color(240)
    m.INSTA_DRAW = 1

    # Flash the screen at startup:
    mask = [int(bool(x)) for x in range(1,26)]   # list with 25 "1" values
    m.pixel_mask(mask)          # Display the mask
    sleep(0.5)
    m.clear_all()               # Clear the screen

    # Set up WiFi:
    ssid = [
        'meWIFI-Classroom', # class wifi
        'Manny :)', # phone hotspot
        'EKOWN5108' # home network
        #'iPhone (9)' # home network
        ]
    password = [
        'analysis-SUNRISE-grecian', # class wifi password
        'bruhhhhh', # phone hotspot password
        'christopher416' # home network password
        #'basketball' # home network password
        ]
    ip = wifi.connect(ssid, password)
    print(ip)

    # Scroll host portion of IP address on Matrix display:
    if ip == 'no connection':
        host = ip
    else:
        host = ip.split('.')[3]
    m.pixel_color(20)
    m.text_scroll(host, delay=150)

    # Run additional code by importing other modules:
    
    ##### Many lines within this code is not necessary for the primary function of the code to work,
    ##### but instead is used to prevent any wrong inputs into Adafruit from causing an error and stopping our code.
    
    import json
    from urllib import urlopen
    import math
    from machine import Pin, PWM, SoftI2C
    from time import sleep
    from mpu6886 import MPU6886
    from umqtt.robust import MQTTClient
    import os

    # Set up IMU:
    i2c = SoftI2C(scl=Pin(21), sda=Pin(25))
    sensor = MPU6886(i2c)
    
    # Declaring variables that will be used to track rotation for phase 2
    offset_angle = 0           
    time_interval = 0.01
    current_angular_velocity = 0
    count = 0
    angle_degrees_1 = 0
    angle_degrees_2 = 0

    # Connect to Adafruit IO MQTT broker using unsecure TCP (port 1883)
    # (To use a secure connection (encrypted) with TLS
    # set MQTTClient initializer parameter to "ssl=True",
    # uses about 9kB of heap memory)
    ADAFRUIT_IO_URL = b'io.adafruit.com'
    ADAFRUIT_USERNAME =b'cnwoke20'
    ADAFRUIT_IO_KEY = b'aio_xzDW040DIuw0NJpSrlOa61vf1uAa'
    random_num = int.from_bytes(os.urandom(3), 'little') # create random clientID
    mqtt_client_id = bytes('client_'+str(random_num), 'utf-8')
    client = MQTTClient(client_id=mqtt_client_id,
    server=ADAFRUIT_IO_URL,
    user=ADAFRUIT_USERNAME,
    password=ADAFRUIT_IO_KEY,
    ssl=False)

    try:
        client.connect()
    except Exception as e:
        print('could not connect to MQTT server {type(e).__name__}{e}')

    # Declaring variables that will be used to keep track of incoming data from Adafruit and variables used during phase 1 and 2
    positions_file_updated = 0
    coordinates_file_updated = 0
    phasetwo_file_updated = 0
    my_team_number = 0
    team_number_updated = 0
    idx = 0
    on_first = False
    x_a = 0
    y_a = 0
    z_a = 0

    # Create callback to execute when subscribed data received
    # (see below call to client.set_callback):
    def cb(topic, msg):
        global positions_JSON, coordinates_JSON, phasetwo_JSON, laser_state, positions_file_updated, coordinates_file_updated, idx
        global my_team_number, team_number_updated, phasetwo_file_updated, x_a, y_a, z_a, on_first, angle_degrees_1, angle_degrees_2, current_angular_velocity, count, time_interval, offset_angle
        
        # Assigns our team number once entered from Adafruit
        if topic == mqtt_feed_my_number:
            my_team_number = int(msg.decode('utf-8'))
            team_number_updated = 1
            print(f"My team number is {my_team_number}")
        
        # Turns or laser on or off based off input from Adafruit
        elif topic == mqtt_feed_laser_state:
                    laser_state = str(msg.decode('utf-8'))
                    if laser_state == "ON":
                        laser.on()
                        print("Laser is ON")
                    elif laser_state == "OFF":
                        laser.off()
                        print("Laser is OFF")
         
        # Detects if JSON file for team number to position was entered from Adafruit 
        elif topic == mqtt_feed_positions_file:
            positions_JSON = str(msg.decode('utf-8'))
            positions_file_updated = 1
            print("Positions file is uploaded")
        
        # Detects if JSON file for position to coordinates was entered from Adafruit 
        elif topic == mqtt_feed_coordinates_file:
            coordinates_JSON = str(msg.decode('utf-8'))
            coordinates_file_updated = 1
            print("Coordinates file is uploaded")
        
        # Detects if Phase 1 button was clicked in Adafruit
        elif topic == mqtt_feed_targeting_sequence: 
            
            # Checks if first JSON file was uploaded and gathers the data if true
            if positions_file_updated == 1:
                teams_data = get_json(positions_JSON)
                teams = teams_data['teams'] 
                teams_info = {}
                for team in teams:
                    team_number = team['team_number']
                    position_number = team['position_number']
                    teams_info[team_number] = {'position': position_number}
            else:
                print("Upload positions JSON file first")

            # Checks if second JSON file was uploaded and gathers the data if true
            if coordinates_file_updated == 1:
                positions_data = get_json(coordinates_JSON)
                positions = positions_data['positions'] 
                positions_info = {}
                for position in positions:
                    position_number = position['position_number']
                    coordinates = (position['x'], position['y'], position['z'])
                    positions_info[position_number] = {'coordinates': coordinates}
            else:
                print("Upload coordinates JSON file first")
            
            # Checks if team number was entered into Adafruit
            if team_number_updated == 0:
                print("Upload your team number")
            
            # Starts the automatic targeting sequence for Phase 1 once all necessary info is entered
            elif (positions_file_updated == 1) and (coordinates_file_updated == 1) and (team_number_updated == 1):
                
                # Assigning our team's coordinates
                x_a, y_a, z_a = positions_info[teams_info[my_team_number]['position']]['coordinates']

                # This for-loop is used to target each team in order from 1-12 excluding our team
                for other_team_number in range(1, 13):  # Assuming teams are numbered from 1 to 12
                    if other_team_number != my_team_number:
                        
                        # Assigning other team's coordinates
                        x_b, y_b, z_b = positions_info[teams_info[other_team_number]['position']]['coordinates']
                        
                        try:
                            
                            # Sends the current targeted team's coordinates to Adafruit
                            client.publish(mqtt_feed_target_number,
                                bytes(str(other_team_number), 'utf-8'),
                                qos=0)  
                        except KeyboardInterrupt:
                            print('Exiting')
                            client.disconnect()

                        # Calculates the angle between our team and the target team
                        angle_degrees_1 = math.atan2((y_b - y_a), (x_b - x_a)) * (180 / math.pi)
                        distance = math.sqrt((x_b - x_a)**2 + (y_b - y_a)**2)
                        angle_degrees_2 = math.atan2((z_b - z_a), distance) * (180 / math.pi)
                        if y_b < y_a:
                            angle_degrees_1 += 360  
                        if angle_degrees_2 < 0:
                            angle_degrees_2 = 0
                        
                        # Moves the motors and turns laser on for 2 seconds then off
                        servo1(round(angle_degrees_1))
                        servo2(round(angle_degrees_2))
                        sleep(2)
                        laser.on()
                        sleep(2)
                        laser.off()
                        sleep(2)
                    
                # Clears target number from Adafruit once Phase 1 ends and turns first motor to a certain postion for easier access to external battery    
                client.publish(mqtt_feed_target_number,
                    bytes(str('-'), 'utf-8'),
                    qos=0)
                servo1(90)
        
        # Detects if moving mode was started in Adafruit for Phase 2
        elif topic == mqtt_feed_moving_state:
            moving_state = str(msg.decode('utf-8'))
            
            # If moving mode is ON and all neccesary data is uploaded, then begin tracking the rotation 
            if moving_state == "ON":
                if (positions_file_updated == 1) and (coordinates_file_updated == 1) and (team_number_updated == 1):
                    if phasetwo_file_updated == 1:
                        on_first = True
                        idx = 1
                        print("Moving mode is ON")
                        while idx == 1:
                            current_angular_velocity += round(sensor.gyro[2], 1)
                            count += 1
                            print(current_angular_velocity)
                            sleep(0.01)
                            client.check_msg()
                    elif phasetwo_file_updated == 0:
                        print("Upload target file first")
                else:
                    print("Update Phase 1 information first")
            
            # If the moving mode is turned OFF, then stop tracking rotation and calculate the current angle of rotation
            elif moving_state == "OFF":
                if on_first == True:
                    idx = 0
                    print("Moving mode is OFF")
                    average_angular_velocity = current_angular_velocity / count
                    average_angular_displacement = average_angular_velocity * (count * time_interval)
                    current_angle = average_angular_displacement * 180 / math.pi
                    if current_angle < 0:
                        
                        # Calibrated to be as accurate as possible in the clockwise direction
                        offset_angle = current_angle * 1.2 
                    else:
                        
                        # Calibrated to be as accurate as possible in the counterclockwise direction
                        offset_angle = current_angle * 1.14
                    
                    # Accounts for multiple full rotations
                    offset_angle = math.fmod(offset_angle, 360)
                    print(f'Offset angle is {offset_angle}')
                    teams_data = get_json(positions_JSON)
                    teams = teams_data['teams'] 
                    teams_info = {}
                    for team in teams:
                        team_number = team['team_number']
                        position_number = team['position_number']
                        teams_info[team_number] = {'position': position_number}
                    positions_data = get_json(coordinates_JSON)
                    positions = positions_data['positions'] 
                    positions_info = {}
                    for position in positions:
                        position_number = position['position_number']
                        coordinates = (position['x'], position['y'], position['z'])
                        positions_info[position_number] = {'coordinates': coordinates}
                    
                    # Assign our team's coordinates and the target's coordinates for Phase 2
                    x_a, y_a, z_a = positions_info[teams_info[my_team_number]['position']]['coordinates']
                    target_data = get_json(phasetwo_JSON)
                    x_t = target_data['x']
                    y_t = target_data['y']
                    z_t = target_data['z']

                    # Calculate the angle between our team and the target in Phase 2
                    angle_degrees_1 = math.atan2((y_t - y_a), (x_t - x_a)) * (180 / math.pi) 
                    distance = math.sqrt((x_t - x_a)**2 + (y_t - y_a)**2)
                    angle_degrees_2 = math.atan2((z_t - z_a), distance) * (180 / math.pi) 
                    if y_t < y_a:
                        angle_degrees_1 += 360
                    angle_degrees_1 -= offset_angle
                    if angle_degrees_1 > 360:
                        angle_degrees_1 -= 360
                    if angle_degrees_1 < 0:
                        angle_degrees_1 += 360
                    if angle_degrees_2 < 0:
                        angle_degrees_2 = 0
                        
                    # Sends the current positons of the motors to Adafruit to be used to help adjust if target is missed for Phase 2
                    client.publish(mqtt_feed_offset_angle,
                        bytes(str(f'{round(angle_degrees_1)},{round(angle_degrees_2)}'), 'utf-8'),
                        qos=0)
                    # Waits 8 seconds before motors start to move for targeting in Phase 2
                    sleep(8)
                    servo1(round(angle_degrees_1))
                    servo2(round(angle_degrees_2))
                    sleep(2)
                    laser.on()
                    sleep(2)
                    laser.off()
                    sleep(2)
                    while idx == 0:
                            client.check_msg()
                else:
                    pass
        
        # Detects if JSON file for target's coordinates in Phase 2 was entered from Adafruit  
        elif topic == mqtt_feed_phasetwo_file:
            phasetwo_JSON = str(msg.decode('utf-8'))
            phasetwo_file_updated = 1
            print("Target file is uploaded")
        
        # Detects if angles used to adjust targeting in Phase 2 was entered from Adafruit
        elif topic == mqtt_feed_adjust_angle:
            adjust_angle = str(msg.decode('utf-8'))
            
            # User enters two angles to allow adjustment in four directions (up, down, left, right)
            # The following code splits the string and assigns the angles to variables
            split_values = adjust_angle.split(',')
            r = float(split_values[0])
            z = float(split_values[1])
            if z > 180:
                z = 0
            print("Adjusted angles uploaded")
            
            # Moves the motors to the adjusted angle and turns laser on for 2 seconds then off
            servo1(round(angle_degrees_1 + r))
            servo2(round(angle_degrees_2 + z))
            sleep(2)
            laser.on()
            sleep(2)
            laser.off()
            sleep(2)
                
    # Set up publish feeds:
    mqtt_feed_target_number = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'target_number'), 'utf-8')
    mqtt_feed_offset_angle = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'offset_angle'), 'utf-8')

    # Set up subscribe feed & callback:
    mqtt_feed_positions_file = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'positions_file'), 'utf-8')
    mqtt_feed_coordinates_file = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'coordinates_file'), 'utf-8')
    mqtt_feed_targeting_sequence = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'targeting_sequence'), 'utf-8')
    mqtt_feed_laser_state = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'laser_state'), 'utf-8')
    mqtt_feed_my_number = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'my_number'), 'utf-8')
    mqtt_feed_moving_state = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'moving_state'), 'utf-8')
    mqtt_feed_phasetwo_file = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'phasetwo_file'), 'utf-8')
    mqtt_feed_adjust_angle = bytes('{:s}/feeds/{:s}'.format(ADAFRUIT_USERNAME,
    'adjust_angle'), 'utf-8')
    client.set_callback(cb)
    client.subscribe(mqtt_feed_positions_file)
    client.subscribe(mqtt_feed_coordinates_file)
    client.subscribe(mqtt_feed_targeting_sequence)
    client.subscribe(mqtt_feed_laser_state)
    client.subscribe(mqtt_feed_my_number)
    client.subscribe(mqtt_feed_moving_state)
    client.subscribe(mqtt_feed_phasetwo_file)
    client.subscribe(mqtt_feed_adjust_angle)

    # Set up pins used for laser and motor signals
    laser = Pin(33, Pin.OUT)
    pwm1 = PWM(Pin(23), freq=50, duty = 0)
    pwm2 = PWM(Pin(19), freq=50, duty = 0) 

    # Read JSON from a web page and return a dictionary with resulting data:
    def get_json(url):
        f = urlopen(url)
        return(json.loads(f.body))
    
    # Maps my pulse width range to degrees
    def map_angle_to_value1(angle):
        original_min = -4
        original_max = 320
        new_min = 1076
        new_max = 8843
        mapped_value = int(((angle - original_min) * (new_max - new_min) / (original_max - original_min)) + new_min)
        return int(mapped_value)
    def map_angle_to_value2(angle):
        original_min = -10
        original_max = 300
        new_min = 1076
        new_max = 8843
        mapped_value = int(((angle - original_min) * (new_max - new_min) / (original_max - original_min)) + new_min)
        return int(mapped_value)
    
    # Moves servo motor's arm to desired angle
    def servo1(angle1):
        pulse_width1 = map_angle_to_value1(angle1)
        if pulse_width1 < 1076:
            pulse_width1 = 1076
        if pulse_width1 > 8843:
            pulse_width1 = 8843
        pwm1.duty_u16(pulse_width1)
    def servo2(angle2):
        pulse_width2 = map_angle_to_value2(angle2)
        if pulse_width2 < 1076:
            pulse_width2 = 1076
        if pulse_width2 > 8843:
            pulse_width2 = 8843
        pwm2.duty_u16(pulse_width2)
    
    # Checks for information coming from Adafruit
    while True:
        try: 
            client.check_msg()     
        except KeyboardInterrupt:
                    print('Exiting')
                    client.disconnect()
                    break
    try:
        pass 
    except KeyboardInterrupt:
        pwm.deinit()       