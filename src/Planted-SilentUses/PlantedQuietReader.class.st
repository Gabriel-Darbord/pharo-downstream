"
My code looks like the one of `PlantedReader`, and all of it still works after the planted change. The tool must say nothing about me.

```smalltalk
PlantedQuietReader new oldest
```
"
Class {
	#name : 'PlantedQuietReader',
	#superclass : 'Object',
	#category : 'Planted-SilentUses',
	#package : 'Planted-SilentUses'
}

{ #category : 'accessing' }
PlantedQuietReader >> hooked [

	<plantedShelfHook>
	^ self
]

{ #category : 'accessing' }
PlantedQuietReader >> names [

	^ #( oldest youngest )
]

{ #category : 'accessing' }
PlantedQuietReader >> oldest [

	^ PlantedShelf new oldest
]

{ #category : 'accessing' }
PlantedQuietReader >> oldestBeforeSomeVersion: aPlantedArchive [

	| version |
	version := SystemVersion current major.
	version < 12 ifTrue: [ ^ aPlantedArchive oldest ].
	^ nil
]

{ #category : 'accessing' }
PlantedQuietReader >> oldestIfAny: aPlantedArchive [

	^ (aPlantedArchive respondsTo: #oldest)
		  ifTrue: [ aPlantedArchive oldest ]
		  ifFalse: [ nil ]
]

{ #category : 'accessing' }
PlantedQuietReader >> oldestOfShelf: aPlantedShelf [

	^ aPlantedShelf oldest
]

{ #category : 'accessing' }
PlantedQuietReader >> oldestOfThing: thing [

	^ thing oldest
]

{ #category : 'accessing' }
PlantedQuietReader >> oldestOnOldPharo: aPlantedArchive [

	^ SystemVersion current major < 12
		  ifTrue: [ aPlantedArchive oldest ]
		  ifFalse: [ nil ]
]

{ #category : 'accessing' }
PlantedQuietReader >> register [

	^ Smalltalk at: #PlantedRegister ifAbsent: [ nil ]
]

{ #category : 'accessing' }
PlantedQuietReader >> shelfLimit [

	^ PlantedArchive new class name size
]

{ #category : 'accessing' }
PlantedQuietReader >> smallestOf: thing [

	^ thing smallest
]

{ #category : 'accessing' }
PlantedQuietReader >> youngest [

	^ PlantedArchive new youngest
]
