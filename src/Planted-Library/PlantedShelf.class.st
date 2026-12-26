"
I am a part of the planted library, which stands for Pharo when the tool is tested. I have methods with the names of those that the planted change takes from `PlantedArchive`. It leaves mine as they are.

```smalltalk
PlantedShelf new oldest
```
"
Class {
	#name : 'PlantedShelf',
	#superclass : 'PlantedStore',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'accessing' }
PlantedShelf >> hooks [

	^ Pragma allNamed: #plantedShelfHook in: self class
]

{ #category : 'accessing' }
PlantedShelf >> oldest [

	^ 'the oldest of a shelf'
]

{ #category : 'initialization' }
PlantedShelf >> restore [

	^ 'restored by a machine'
]
