"
Each of my methods uses one thing that the planted change takes away, and no test runs them. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedReader new oldest
```
"
Class {
	#name : 'PlantedReader',
	#superclass : 'Object',
	#category : 'Planted-Uses',
	#package : 'Planted-Uses'
}

{ #category : 'accessing' }
PlantedReader >> archive [

	^ PlantedDefaultArchive new
]

{ #category : 'accessing' }
PlantedReader >> biggestOf: thing [

	^ thing biggest
]

{ #category : 'adding' }
PlantedReader >> carry: thing [

	^ thing perform: #carry:to: with: 'it' with: 'here'
]

{ #category : 'initialization' }
PlantedReader >> close: thing [

	^ thing closeArchive
]

{ #category : 'enumerating' }
PlantedReader >> dustOf: things [

	^ things collect: #dusty
]

{ #category : 'accessing' }
PlantedReader >> hooked [

	<plantedArchiveHook>
	^ self
]

{ #category : 'accessing' }
PlantedReader >> newest [

	^ PlantedArchive new newest
]

{ #category : 'accessing' }
PlantedReader >> nicknameOf: thing [

	^ thing nickname
]

{ #category : 'accessing' }
PlantedReader >> oldest [

	^ PlantedArchive new oldest
]

{ #category : 'accessing' }
PlantedReader >> oldestOf: aPlantedArchive [

	^ aPlantedArchive oldest
]

{ #category : 'accessing' }
PlantedReader >> oldestOf: aPlantedArchive for: aDictionary [

	| thing |
	thing := aDictionary at: SystemVersion current major printString ifAbsent: [ ^ nil ].
	thing isEmpty ifTrue: [ ^ aPlantedArchive oldest ].
	^ thing
]

{ #category : 'accessing' }
PlantedReader >> oldestOf: aPlantedArchive in: aDictionary [

	^ aDictionary at: #oldest ifAbsent: [ aPlantedArchive oldest ]
]

{ #category : 'accessing' }
PlantedReader >> oldestOfAll: things [

	things printed.
	things archiveFooter.
	^ things oldest
]

{ #category : 'accessing' }
PlantedReader >> oldestUpTo3: aPlantedArchive [

	^ aPlantedArchive oldest
]

{ #category : 'accessing' }
PlantedReader >> register [

	^ PlantedRegister new
]

{ #category : 'accessing' }
PlantedReader >> shelfLimit [

	^ PlantedArchive new shelfLimit
]
