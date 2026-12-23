"
I am a part of the planted library, which stands for Pharo when the tool is tested. After the planted change `#read` reads memory that is not mapped, and the VM crashes.

```smalltalk
PlantedMemory new read
```
"
Class {
	#name : 'PlantedMemory',
	#superclass : 'Object',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'accessing' }
PlantedMemory >> read [

	^ 0
]
